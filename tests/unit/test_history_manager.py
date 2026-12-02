
import json
import tempfile
import unittest
import threading

from pathlib import Path
from multiprocessing import Process

from core.history_manager import append_history_record


def write_records(history_path, process_id):

    for index in range(25):

        append_history_record(
            {
                "operation_id": f"process-{process_id}",
                "event": "test_event",
                "process_id": process_id,
                "record_index": index
            },
            Path(history_path)
        )


def write_thread_records(history_path, thread_id):

    for index in range(25):

        append_history_record(
            {
                "operation_id": f"thread-{thread_id}",
                "event": "test_event",
                "thread_id": thread_id,
                "record_index": index
            },
            Path(history_path)
        )


class TestHistoryManager(unittest.TestCase):

    def test_concurrent_process_writes(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            history_path = Path(temp_dir) / "history.jsonl"

            processes = []

            for process_id in range(4):

                process = Process(
                    target=write_records,
                    args=(str(history_path), process_id)
                )

                processes.append(process)
                process.start()

            for process in processes:
                process.join(timeout=30)

            for process in processes:

                self.assertFalse(process.is_alive())
                self.assertEqual(process.exitcode, 0)

            records = []

            with history_path.open("r", encoding="utf-8") as file:
                for line in file:
                    records.append(json.loads(line))

            self.assertEqual(len(records), 100)

            for process_id in range(4):

                process_records = [
                    record for record in records
                    if record["process_id"] == process_id
                ]

                self.assertEqual(len(process_records), 25)

            print("\nCONCURRENT PROCESS TEST BAŞARILI!")
            print("Process sayısı: 4")
            print("Toplam kayıt: 100")
            print("Bozuk JSON kaydı: 0")

    def test_concurrent_thread_writes(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            history_path = Path(temp_dir) / "history.jsonl"

            threads = []

            for thread_id in range(8):

                thread = threading.Thread(
                    target=write_thread_records,
                    args=(str(history_path), thread_id)
                )

                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join(timeout=30)

            for thread in threads:
                self.assertFalse(
                    thread.is_alive(),
                    "Thread zamanında tamamlanmadı."
                )

            records = []

            with history_path.open("r", encoding="utf-8") as file:

                for line in file:
                    records.append(json.loads(line))

            self.assertEqual(len(records), 200)

            for thread_id in range(8):

                thread_records = [
                    record for record in records
                    if record["thread_id"] == thread_id
                ]

                self.assertEqual(len(thread_records), 25)

            print("\nCONCURRENT THREAD TEST BAŞARILI!")
            print("Thread sayısı: 8")
            print("Toplam kayıt: 200")
            print("Bozuk JSON kaydı: 0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
