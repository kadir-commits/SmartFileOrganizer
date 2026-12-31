import hashlib
import json
import tempfile
import threading
import unittest

from pathlib import Path
from unittest.mock import patch
from core.task_manager import TaskManager
from core.history_manager import get_operation_history_path

from core.engine import OrganizerEngine
from core.rollback_protection import (
    add_protected_file,
    initialize_protection_file,
)
from organizer.file_mover import move_file as real_move_file

class TestEngineRollbackProtection(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.source_folder = self.root / "source"
        self.source_folder.mkdir()

        self.history_path = self.root / "history.jsonl"
        self.protection_path = self.root / "rollback_protection.json"

        self.protection_patch = patch(
            "core.rollback_protection.ROLLBACK_PROTECTION_PATH",
            self.protection_path
        )
        self.protection_patch.start()

        initialize_protection_file()

        # Engine'in diğer bileşenlerini başlatmadan
        # yalnızca _process_task metodunu test ediyoruz.
        self.engine = OrganizerEngine.__new__(OrganizerEngine)
        self.engine.source_folder = self.source_folder.resolve()
        self.engine.history_path = self.history_path

        self.engine._file_operation_lock = threading.Lock()
        self.engine._rollback_lock = threading.Lock()
        self.engine._operation_lock = threading.Lock()
        self.engine._operation_remaining = {}

    def tearDown(self):
        self.protection_patch.stop()
        self.temp_dir.cleanup()

    def test_protected_file_is_not_moved(self):
        # Test dosyasını oluştur.
        file_path = self.source_folder / "protected.txt"
        original_content = "Rollback ile geri getirilen dosya."

        file_path.write_text(original_content, encoding="utf-8")

        # Dosyanın hash değerini hesapla.

        file_hash = hashlib.sha256(
            file_path.read_bytes()
        ).hexdigest()

        # Dosyayı rollback korumasına ekle.
        add_protected_file(
            file_path,
            file_hash,
            "rollback-operation"
        )

        task = {
            "path": str(file_path),
            "operation_id": "engine-test-operation",
            "category": "documents"
        }

        # Engine dosyayı işlemeye çalışsın.
        result = self.engine._process_task(task)

        # Dosya taşınmamalı.
        self.assertEqual(result, "skipped")
        self.assertTrue(file_path.exists())
        self.assertEqual(
            file_path.read_text(encoding="utf-8"),
            original_content
        )

        # Hedef klasör oluşturulmamalı.
        self.assertFalse(
            (self.source_folder / "documents").exists()
        )

        # History kaydında koruma nedeniyle atlandığı görülmeli.
        operation_history_path = get_operation_history_path(
            "engine-test-operation",
            self.history_path
        )

        history = operation_history_path.read_text(encoding="utf-8")

        self.assertIn("file_move_skipped", history)
        self.assertIn("File is protected by rollback.", history)

    def test_direct_protection_update_does_not_synchronize_with_active_worker(self):
        file_path = self.source_folder / "race.txt"
        file_path.write_text(
            "Race condition test.",
            encoding="utf-8"
        )

        task = {
            "path": str(file_path),
            "operation_id": "worker-operation",
            "category": "documents"
        }

        move_reached = threading.Event()
        allow_move = threading.Event()

        results = {}
        worker_errors = []

        def controlled_move(file_info, destinations):
            # Worker koruma kontrolünü geçmiş durumda.
            move_reached.set()

            if not allow_move.wait(timeout=5):
                raise TimeoutError("Move operation timed out.")

            return real_move_file(file_info, destinations)

        def run_task():
            try:
                results["result"] = self.engine._process_task(task)
            except Exception as error:
                worker_errors.append(error)

        with patch(
                "core.engine.move_file",
                side_effect=controlled_move
        ):
            worker = threading.Thread(target=run_task)
            worker.start()

            try:
                self.assertTrue(
                    move_reached.wait(timeout=5),
                    "Worker did not reach the move operation."
                )

                file_hash = hashlib.sha256(
                    file_path.read_bytes()
                ).hexdigest()

                add_protected_file(
                    file_path,
                    file_hash,
                    "rollback-operation"
                )

            finally:
                allow_move.set()
                worker.join(timeout=5)

        self.assertFalse(
            worker.is_alive(),
            "Worker thread did not terminate."
        )

        if worker_errors:
            raise worker_errors[0]

        self.assertEqual(results["result"], "completed")
        self.assertFalse(file_path.exists())
        self.assertTrue(
            (self.source_folder / "documents" / "race.txt").exists()
        )

    def test_worker_waits_until_rollback_protection_is_created(self):
        operation_id = "rollback-race-operation"

        source = self.source_folder / "race.txt"
        category = self.source_folder / "documents"
        category.mkdir()

        destination = category / "race.txt"
        content = "Real rollback concurrency test."

        destination.write_text(content, encoding="utf-8")


        expected_hash = hashlib.sha256(
            destination.read_bytes()
        ).hexdigest()

        # Gerçek rollback için gerekli geçmiş kayıtları.
        records = [
            {
                "operation_id": operation_id,
                "event": "operation_started",
                "source_folder": str(self.source_folder)
            },
            {
                "operation_id": operation_id,
                "event": "file_move_completed",
                "source_path": str(source),
                "destination_path": str(destination),
                "sha256": expected_hash
            },
            {
                "operation_id": operation_id,
                "event": "operation_finished",
                "status": "completed"
            }
        ]

        with self.history_path.open("w", encoding="utf-8") as file:
            for record in records:
                file.write(json.dumps(record) + "\n")

        protection_started = threading.Event()
        allow_protection = threading.Event()
        worker_waiting = threading.Event()

        results = {}
        errors = []

        # Worker'ın kilidi alamadığı anı gözlemleyen test kilidi.
        # Worker'ın kilidi alamadığı anı gözlemleyen test kilidi.
        class ObservableLock:

            def __init__(self):
                self.lock = threading.Lock()

            def __enter__(self):
                if threading.current_thread().name == "rollback-race-worker":
                    if not self.lock.acquire(blocking=False):
                        worker_waiting.set()
                        self.lock.acquire()
                else:
                    self.lock.acquire()

                return self

            def __exit__(self, exc_type, exc_value, traceback):
                self.lock.release()
                return False

        self.engine._file_operation_lock = ObservableLock()

        # Gerçek koruma kaydını geciktir.
        def controlled_add_protection(path, file_hash, rollback_id):
            protection_started.set()

            if not allow_protection.wait(timeout=5):
                raise TimeoutError("Protection synchronization timed out.")

            add_protected_file(path, file_hash, rollback_id)

        def run_rollback():
            try:
                results["rollback"] = self.engine.rollback(operation_id)
            except Exception as error:
                errors.append(error)

        def run_worker():
            try:
                results["worker"] = self.engine._process_task({
                    "path": str(source),
                    "operation_id": "worker-operation",
                    "category": "documents"
                })
            except Exception as error:
                errors.append(error)

        with patch(
                "organizer.rollback.add_protected_file",
                side_effect=controlled_add_protection
        ):
            rollback_thread = threading.Thread(
                target=run_rollback,
                name="rollback-race-thread"
            )

            worker_thread = threading.Thread(
                target=run_worker,
                name="rollback-race-worker"
            )

            rollback_thread.start()

            try:
                self.assertTrue(
                    protection_started.wait(timeout=5),
                    "Rollback did not reach protection creation."
                )

                worker_thread.start()

                self.assertTrue(
                    worker_waiting.wait(timeout=5),
                    "Worker did not wait for the file operation lock."
                )

                # Worker kilit beklerken rollback devam edebilir.
                self.assertTrue(source.is_file())


            finally:

                allow_protection.set()

                rollback_thread.join(timeout=5)

                if worker_thread.ident is not None:
                    worker_thread.join(timeout=5)

        self.assertFalse(rollback_thread.is_alive())
        self.assertFalse(worker_thread.is_alive())

        if errors:
            raise errors[0]

        # Rollback başarılı olmalı.
        self.assertEqual(results["rollback"]["failed"], [])
        self.assertEqual(results["rollback"]["successful"], [str(source)])

        # Worker, rollback korumasını gördükten sonra dosyayı atlamalı.
        self.assertEqual(results["worker"], "skipped")

        self.assertTrue(source.is_file())
        self.assertFalse(destination.exists())

        self.assertFalse(self.engine._file_operation_lock.lock.locked())

    def test_rollback_rejects_queued_task(self):
        file_path = self.source_folder / "queued.txt"
        file_path.write_text("queued content", encoding="utf-8")

        self.engine.task_manager = TaskManager()

        self.engine.task_manager.add_task({
            "type": "organize_file",
            "path": str(file_path)
        })

        status = self.engine.task_manager.get_status()
        self.assertEqual(status["pending_tasks"], 1)

        operation_id = "queued-operation"
        self.engine._operation_remaining[operation_id] = 1

        with self.assertRaisesRegex(
                RuntimeError,
                "Operation hâlâ devam ediyor"
        ):
            self.engine.rollback(operation_id)

    def test_rollback_rejects_processing_task(self):
        file_path = self.source_folder / "processing.txt"
        file_path.write_text("processing content", encoding="utf-8")

        self.engine.task_manager = TaskManager()

        self.engine.task_manager.add_task({
            "type": "organize_file",
            "path": str(file_path)
        })

        task = self.engine.task_manager.get_task(timeout=0)

        self.assertIsNotNone(task)

        status = self.engine.task_manager.get_status()
        self.assertEqual(status["active_tasks"], 1)

        operation_id = "processing-operation"
        self.engine._operation_remaining[operation_id] = 1

        with self.assertRaisesRegex(
                RuntimeError,
                "Operation hâlâ devam ediyor"
        ):
            self.engine.rollback(operation_id)


if __name__ == "__main__":
    unittest.main()
