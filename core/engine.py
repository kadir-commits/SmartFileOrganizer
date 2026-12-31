
import logging
import time

from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Event, Lock

from core.paths import APP_DATA_DIR
from organizer.scanner import scan
from organizer.classifier import classify
from organizer.file_validator import (
    validate,
    check_file_stability,
    verify_file_stability
)
from organizer.file_mover import (
    create_destination,
    move_file,
    calculate_hash
)

from monitoring.folder_watcher import FolderWatcher
from monitoring.event_handler import OrganizerEventHandler

from core.rule_manager import RuleManager
from organizer.rule_engine import evaluate_rules

from core.task_manager import TaskManager
from core.history_manager import create_operation, record_event
from core.rollback_protection import is_file_protected
from core.config_manager import load_config
from core.process_lock import ProcessLock



logger = logging.getLogger(__name__)


class OrganizerEngine:

    def __init__(
            self,
            source_folder: Path | None = None,
            history_path: Path | None = None,
            rule_manager: RuleManager | None = None
    ):

        self._rollback_lock = Lock()
        self._file_operation_lock = Lock()

        self.config = load_config()

        self.rule_manager = rule_manager if rule_manager is not None else RuleManager()

        if source_folder is None:
            source_folder = self.config["source_folder"]

        self.source_folder = Path(source_folder).resolve()

        if history_path is None:
            history_path = (
                Path(__file__).resolve().parents[1]
                / "data"
                / "history.jsonl"
            )

        self.history_path = Path(history_path)

        # --------------------------------------------------
        # TASK MANAGEMENT
        # --------------------------------------------------

        self.task_manager = TaskManager()

        # --------------------------------------------------
        # PROCESS LOCK
        # --------------------------------------------------

        self.process_lock = ProcessLock(
            APP_DATA_DIR / "engine.lock"
        )

        # --------------------------------------------------
        # THREADS AND EVENTS
        # --------------------------------------------------

        self._worker_thread = None
        self._monitor_thread = None

        self._event_queue = Queue()

        self._pause_event = Event()
        self._pause_event.set()

        self._state_lock = Lock()
        self._operation_lock = Lock()
        self._worker_gate = Lock()

        self._state = "created"

        self._operation_remaining = {}
        self._operation_errors = {}

        # --------------------------------------------------
        # FOLDER WATCHER
        # --------------------------------------------------

        self.event_handler = OrganizerEventHandler(
            self.source_folder,
            self._on_file_detected
        )

        self.folder_watcher = FolderWatcher(
            self.source_folder,
            self.event_handler
        )

    # ======================================================
    # ENGINE LIFECYCLE
    # ======================================================

    def start(self) -> None:

        with self._state_lock:

            if self._state != "created":
                raise RuntimeError(
                    "Engine can only be started once."
                )

            if not self.source_folder.is_dir():
                raise NotADirectoryError(self.source_folder)

            if not self.process_lock.acquire():
                raise RuntimeError(
                    "Another Engine instance is already running."
                )

            self._state = "running"

        try:

            # Dosya taşıma worker'ı
            self._worker_thread = Thread(
                target=self._worker,
                name="OrganizerWorker",
                daemon=False
            )

            # Dosya kararlılığını kontrol eden worker
            self._monitor_thread = Thread(
                target=self._monitor_events,
                name="FileStabilityWorker",
                daemon=False
            )

            self._worker_thread.start()
            self._monitor_thread.start()

            # Klasör izlemeyi başlat
            self.folder_watcher.start()

            # Engine başlarken mevcut dosyaları tara.
            self._startup_scan()

            logger.info("OrganizerEngine started.")

        except Exception:

            logger.exception("Engine startup failed.")

            try:
                self.folder_watcher.stop()
            except Exception:
                logger.exception("Watcher cleanup failed.")

            self._event_queue.put(None)
            self._pause_event.set()
            self.task_manager.shutdown()

            if self._monitor_thread is not None:
                self._monitor_thread.join()

            if self._worker_thread is not None:
                self._worker_thread.join()

            self.process_lock.release()

            with self._state_lock:
                self._state = "stopped"

            raise

    def pause(self) -> None:

        with self._state_lock:

            if self._state != "running":
                return

            with self._worker_gate:
                self._state = "paused"
                self._pause_event.clear()

    def resume(self) -> None:

        with self._state_lock:

            if self._state != "paused":
                return

            with self._worker_gate:
                self._state = "running"
                self._pause_event.set()

    def stop(self) -> None:

        with self._state_lock:

            if self._state in {"stopping", "stopped"}:
                return

            if self._state == "created":
                self._state = "stopped"
                self.task_manager.shutdown()
                return

            self._state = "stopping"
            self._pause_event.set()

        try:

            # 1. Yeni dosya olaylarını durdur.
            try:
                self.folder_watcher.stop()
            except Exception:
                logger.exception("FolderWatcher shutdown failed.")

            # 2. Stability worker'a kapanma sinyali gönder.
            self._event_queue.put(None)

            # 3. Stability worker'ın bitmesini bekle.
            if self._monitor_thread is not None:
                self._monitor_thread.join()

            # 4. TaskManager artık yeni görev kabul etmesin.
            self.task_manager.shutdown()

            # 5. Kuyruktaki görevler tamamlanana kadar bekle.
            if self._worker_thread is not None:
                self._worker_thread.join()

        finally:

            self.process_lock.release()

            with self._state_lock:
                self._state = "stopped"

            logger.info("OrganizerEngine stopped.")

    # ======================================================
    # FOLDER WATCHER CALLBACK
    # ======================================================

    def _on_file_detected(self, file_path: Path) -> None:

        with self._state_lock:

            if self._state not in {"running", "paused"}:
                return

        # Watcher thread'i dosyayı beklemez.
        # Yalnızca dosya yolunu olay kuyruğuna bırakır.
        self._event_queue.put(Path(file_path))

    # ======================================================
    # FILE STABILITY MONITOR
    # ======================================================

    def _monitor_events(self) -> None:

        candidates = {}

        while True:

            # Bekleyen dosyaların kontrol zamanını hesapla.
            now = time.monotonic()

            if candidates:

                next_check = min(
                    info["check_at"]
                    for info in candidates.values()
                )

                timeout = max(
                    0.1,
                    min(1.0, next_check - now)
                )

            else:
                timeout = 1.0

            try:
                file_path = self._event_queue.get(
                    timeout=timeout
                )

            except Empty:
                file_path = "NO_EVENT"

            if file_path is None:
                break

            if file_path != "NO_EVENT":

                try:

                    file_path = Path(file_path).resolve()

                    if file_path.parent != self.source_folder:
                        continue

                    file_key = str(file_path).casefold()

                    if file_key not in candidates:

                        if not validate({"path": file_path}):
                            continue

                        file_info = check_file_stability(
                            file_path
                        )

                        if file_info is not None:
                            candidates[file_key] = file_info

                except Exception:
                    logger.exception(
                        "Could not register file candidate."
                    )

            # Bekleme süresi dolan dosyaları kontrol et.
            now = time.monotonic()

            for file_key, file_info in list(candidates.items()):

                if now < file_info["check_at"]:
                    continue

                result = verify_file_stability(file_info)

                if result == "stable":

                    candidates.pop(file_key)

                    try:
                        self._queue_detected_file(
                            file_info["path"]
                        )
                    except Exception:
                        logger.exception(
                            "Stable file could not be queued."
                        )

                elif result == "missing":

                    candidates.pop(file_key)

                elif result == "changed":

                    # Validator yeni kontrol zamanını
                    # zaten belirlemiş durumda.
                    continue

                elif result == "not_due":
                    continue

    def _prepare_file_info(self, file_info: dict) -> dict | None:

        filename = file_info["name"]

        rules = self.rule_manager.get_rules()

        matched_rule = evaluate_rules(
            filename,
            rules
        )

        # Özel kural eşleşti.
        if matched_rule:
            target_folder = matched_rule["target_folder"]

            if not target_folder:
                invalid_chars = '<>:"/\\|?*'

                target_folder = "".join(
                    "_"
                    if char in invalid_chars or ord(char) < 32
                    else char
                    for char in matched_rule["name"]
                ).strip(" .")

            relative_target = Path(target_folder)

            if (
                    relative_target.is_absolute()
                    or relative_target.drive
                    or len(relative_target.parts) != 1
                    or relative_target.name in {".", ".."}
            ):
                logger.warning(
                    "Unsafe rule destination rejected: %s",
                    target_folder
                )
                return None

            destination_path = (
                    self.source_folder / relative_target
            ).resolve()

            if (
                    not destination_path.is_relative_to(self.source_folder)
                    or destination_path == self.source_folder
            ):
                logger.warning(
                    "Unsafe rule destination rejected: %s",
                    destination_path
                )
                return None

            return {
                **file_info,
                "destination_path": str(destination_path),
                "rule_id": matched_rule["id"],
                "rule_name": matched_rule["name"]
            }

        # Özel kural eşleşmediyse normal sınıflandırma.
        classified_files = classify([file_info])

        if not classified_files:
            return None

        classified_file = classified_files[0]

        category = classified_file["category"]

        if not self.config["categories"].get(category, False):
            return None

        return classified_file

    # ======================================================
    # AUTOMATIC TASK CREATION
    # ======================================================

    def _queue_detected_file(self, file_path: Path) -> None:

        file_path = Path(file_path).resolve()

        if not self.config["auto_organize"]:
            return

        if file_path.parent != self.source_folder:
            return

        if not validate({"path": file_path}):
            return

        file_stats = file_path.stat()

        file_info = {
            "name": file_path.name,
            "extension": file_path.suffix,
            "size": file_stats.st_size,
            "path": file_path
        }

        prepared_file_info = self._prepare_file_info(file_info)

        if prepared_file_info is None:
            return

        operation = create_operation(
            self.source_folder,
            self.history_path
        )

        operation_id = operation["operation_id"]

        task = {
            **prepared_file_info,
            "type": "organize_file",
            "operation_id": operation_id
        }

        with self._operation_lock:

            # Worker görevi almadan önce sayaç oluştur.
            self._operation_remaining[operation_id] = 1
            self._operation_errors[operation_id] = 0

            added = self.task_manager.add_task(task)

            if not added:

                self._operation_remaining.pop(
                    operation_id,
                    None
                )

                self._operation_errors.pop(
                    operation_id,
                    None
                )

        if not added:

            record_event(
                operation_id,
                "operation_finished",
                self.history_path,
                status="no_tasks"
            )

            return

        logger.info(
            "Automatic task queued: %s",
            file_path
        )

    # ======================================================
    # STARTUP SCANNING
    # ======================================================

    def _startup_scan(self) -> int:

        if not self.config["auto_organize"]:
            logger.info(
                "Startup scan skipped: auto organization is disabled."
            )
            return 0

        try:
            scanned_files = scan(self.source_folder)

            queued_count = 0

            for file_info in scanned_files:

                file_path = Path(file_info["path"])

                self._event_queue.put(file_path)
                queued_count += 1

            logger.info(
                "Startup scan completed. %s files detected.",
                queued_count
            )

            return queued_count

        except Exception:
            logger.exception("Startup scan failed.")
            return 0

    # ======================================================
    # MANUAL SCANNING
    # ======================================================

    def run_scan(self) -> dict:

        with self._state_lock:

            if self._state not in {"running", "paused"}:
                raise RuntimeError("Engine is not running.")

        if not self.config["auto_organize"]:
            return {
                "operation_id": None,
                "queued": 0,
                "message": "Automatic organization is disabled."
            }

        scanned_files = scan(self.source_folder)

        valid_files = []

        for file_info in scanned_files:
            if not validate(file_info):
                continue

            prepared_file_info = self._prepare_file_info(file_info)

            if prepared_file_info is None:
                continue

            valid_files.append(prepared_file_info)

        if not valid_files:
            return {
                "operation_id": None,
                "queued": 0,
                "message": "No files to organize."
            }

        operation = create_operation(
            self.source_folder,
            self.history_path
        )

        operation_id = operation["operation_id"]

        queued_count = 0

        with self._operation_lock:

            self._operation_remaining[operation_id] = len(valid_files)
            self._operation_errors[operation_id] = 0

            for file_info in valid_files:

                task = {
                    **file_info,
                    "type": "organize_file",
                    "operation_id": operation_id
                }

                if self.task_manager.add_task(task):
                    queued_count += 1

                else:
                    self._operation_remaining[operation_id] -= 1
                    self._operation_errors[operation_id] += 1

            if self._operation_remaining[operation_id] == 0:

                del self._operation_remaining[operation_id]
                del self._operation_errors[operation_id]

        if queued_count == 0:

            record_event(
                operation_id,
                "operation_finished",
                self.history_path,
                status="no_tasks"
            )

        return {
            "operation_id": operation_id,
            "queued": queued_count,
            "message": "Scan completed."
        }

    # ======================================================
    # ORGANIZER WORKER
    # ======================================================

    def _worker(self) -> None:

        while True:

            self._pause_event.wait()

            with self._worker_gate:

                if not self._pause_event.is_set():
                    continue

                task = self.task_manager.get_task(
                    timeout=0.2
                )

            if task is None:

                if self.task_manager.get_status()["shutdown"]:
                    break

                continue

            result = "failed"

            try:

                result = self._process_task(task)

            except Exception as error:

                try:
                    record_event(
                        task["operation_id"],
                        "file_move_failed",
                        self.history_path,
                        source_path=str(Path(task["path"]).resolve()),
                        error=str(error)
                    )

                except OSError:
                    logger.exception(
                        "Could not record failed operation."
                    )

            finally:

                self.task_manager.complete_task(
                    task,
                    result=result
                )

                self._finish_operation_task(
                    task["operation_id"],
                    result
                )

    # ======================================================
    # FILE PROCESSING
    # ======================================================

    def _process_task(self, task: dict) -> str:
        with self._file_operation_lock:
            return self._process_task_locked(task)

    def _process_task_locked(self, task: dict) -> str:

        source_path = Path(task["path"]).resolve()

        # Taşıma öncesi son güvenlik kontrolleri.
        if source_path.parent != self.source_folder:
            return "failed"

        if not validate(task):
            record_event(
                task["operation_id"],
                "file_move_skipped",
                self.history_path,
                source_path=str(source_path),
                reason="File is no longer valid."
            )
            return "skipped"

        # Rollback ile korunan dosyaları yeniden taşıma.
        file_hash = calculate_hash(source_path)

        if is_file_protected(source_path, file_hash):
            record_event(
                task["operation_id"],
                "file_move_skipped",
                self.history_path,
                source_path=str(source_path),
                reason="File is protected by rollback."
            )
            return "skipped"

        # Hedef klasörü belirle.
        if "destination_path" in task:
            destination_folder = Path(
                task["destination_path"]
            ).resolve()
        else:
            destination_folder = (
                    self.source_folder / task["category"]
            ).resolve()

        # Hedefin kaynak klasörün altında kaldığını doğrula.
        if (
                not destination_folder.is_relative_to(self.source_folder)
                or destination_folder == self.source_folder
        ):
            logger.warning(
                "Unsafe destination rejected: %s",
                destination_folder
            )
            return "failed"

        directory_existed = destination_folder.is_dir()

        destinations = create_destination(
            self.source_folder,
            [task]
        )

        if "destination_path" in task:
            destination = destinations[
                str(destination_folder)
            ]
        else:
            destination = destinations[task["category"]]

        if not directory_existed:
            record_event(
                task["operation_id"],
                "directory_created",
                self.history_path,
                path=str(destination.resolve())
            )

        new_path = move_file(task, destinations)

        file_hash = calculate_hash(new_path)

        event_data = {
            "source_path": str(source_path),
            "destination_path": str(new_path.resolve()),
            "sha256": file_hash
        }

        if "rule_id" in task:
            event_data["rule_id"] = task["rule_id"]
            event_data["rule_name"] = task["rule_name"]
        else:
            event_data["category"] = task["category"]

        record_event(
            task["operation_id"],
            "file_move_completed",
            self.history_path,
            **event_data
        )

        return "completed"

    # ======================================================
    # OPERATION TRACKING
    # ======================================================

    def _finish_operation_task(
            self,
            operation_id: str,
            result: str
    ) -> None:

        with self._operation_lock:

            if operation_id not in self._operation_remaining:
                return

            if result == "failed":
                self._operation_errors[operation_id] += 1

            self._operation_remaining[operation_id] -= 1

            if self._operation_remaining[operation_id] == 0:
                status = (
                    "completed"
                    if self._operation_errors[operation_id] == 0
                    else "completed_with_errors"
                )

                record_event(
                    operation_id,
                    "operation_finished",
                    self.history_path,
                    status=status
                )

                del self._operation_remaining[operation_id]
                del self._operation_errors[operation_id]
    # ======================================================
    # STATUS
    # ======================================================

    def get_status(self) -> dict:

        with self._state_lock:
            state = self._state

        return {
            "engine_state": state,
            "watcher_running": self.folder_watcher.is_running,
            "monitor_running": (
                self._monitor_thread is not None
                and self._monitor_thread.is_alive()
            ),
            "task_manager": self.task_manager.get_status()
        }

    # ======================================================
    # MANUAL EXECUTION
    # ======================================================

    def run(self) -> dict:

        self.start()

        try:
            result = self.run_scan()
            self.task_manager.wait_until_empty()
            return result

        finally:
            self.stop()

    # ======================================================
    # ROLLBACK
    # ======================================================

    def rollback(self, operation_id: str) -> dict:

        from organizer.rollback import (
            rollback_operation,
            load_history
        )

        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("Invalid operation ID.")

        if not self._rollback_lock.acquire(blocking=False):
            raise RuntimeError(
                "Another rollback operation is already running."
            )

        try:

            # Operasyon hâlâ çalışıyor veya kuyrukta bekliyor mu?
            with self._operation_lock:

                if operation_id in self._operation_remaining:
                    raise RuntimeError(
                        "Operation hâlâ devam ediyor. Rollback yapılamaz."
                    )

            # Operasyonun geçmiş kaydını oku.
            history = load_history(self.history_path, operation_id)

            operation_started = next(
                (
                    record
                    for record in history
                    if (
                        record.get("operation_id") == operation_id
                        and record.get("event") == "operation_started"
                )
                ),
                None
            )

            if operation_started is None:
                raise ValueError("Operation bulunamadı.")

            # Operasyonun klasörünü doğrula.
            operation_folder = Path(
                operation_started["source_folder"]
            ).resolve()

            if operation_folder != self.source_folder:
                raise RuntimeError(
                    "Operation seçili klasöre ait değil."
                )

            with self._file_operation_lock:
                return rollback_operation(
                    operation_id,
                    self.history_path
                )

        finally:
            self._rollback_lock.release()