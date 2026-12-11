
import json
import tempfile
import unittest

from pathlib import Path

from core.history_manager import read_operations


class TestReadOperations(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.history_path = Path(self.temp_dir.name) / "history.jsonl"

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_records(self, records):

        with self.history_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            for record in records:
                file.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

    def create_operation(
        self,
        operation_id,
        source_folder,
        files,
        status="completed"
    ):

        records = [
            {
                "operation_id": operation_id,
                "event": "operation_started",
                "timestamp": "2026-12-11T10:00:00+00:00",
                "source_folder": str(source_folder),
                "status": "in_progress"
            }
        ]

        for file in files:
            records.append(file)

        records.append({
            "operation_id": operation_id,
            "event": "operation_finished",
            "timestamp": "2026-12-11T10:01:00+00:00",
            "status": status
        })

        return records

    def create_file_event(
        self,
        operation_id,
        event,
        source_path,
        destination_path=None,
        **details
    ):

        record = {
            "operation_id": operation_id,
            "event": event,
            "timestamp": "2026-12-11T10:00:30+00:00",
            "source_path": str(source_path)
        }

        if destination_path is not None:
            record["destination_path"] = str(destination_path)

        record.update(details)

        return record

    # --------------------------------------------------
    # SINGLE COMPLETED OPERATION
    # --------------------------------------------------

    def test_single_completed_operation(self):

        source = Path("C:/Test/file.txt")
        destination = Path("C:/Test/documents/file.txt")

        records = self.create_operation(
            "operation-1",
            "C:/Test",
            [
                self.create_file_event(
                    "operation-1",
                    "file_move_completed",
                    source,
                    destination,
                    category="documents",
                    sha256="abc123"
                )
            ]
        )

        self.write_records(records)

        operations = read_operations(self.history_path)

        self.assertEqual(len(operations), 1)

        operation = operations[0]

        self.assertEqual(operation["successful_count"], 1)
        self.assertEqual(operation["failed_count"], 0)
        self.assertEqual(operation["remaining_count"], 1)
        self.assertTrue(operation["rollback_available"])

    # --------------------------------------------------
    # MULTIPLE FILES
    # --------------------------------------------------

    def test_multiple_files(self):

        records = self.create_operation(
            "operation-2",
            "C:/Test",
            [
                self.create_file_event(
                    "operation-2",
                    "file_move_completed",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt",
                    sha256="hash-a"
                ),
                self.create_file_event(
                    "operation-2",
                    "file_move_completed",
                    "C:/Test/b.txt",
                    "C:/Test/documents/b.txt",
                    sha256="hash-b"
                )
            ]
        )

        self.write_records(records)

        operation = read_operations(self.history_path)[0]

        self.assertEqual(operation["successful_count"], 2)
        self.assertEqual(operation["remaining_count"], 2)
        self.assertEqual(len(operation["files"]), 2)

    # --------------------------------------------------
    # FAILED AND SKIPPED FILES
    # --------------------------------------------------

    def test_failed_and_skipped_files(self):

        records = self.create_operation(
            "operation-3",
            "C:/Test",
            [
                self.create_file_event(
                    "operation-3",
                    "file_move_completed",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt"
                ),
                self.create_file_event(
                    "operation-3",
                    "file_move_failed",
                    "C:/Test/b.txt",
                    error="Permission denied"
                ),
                self.create_file_event(
                    "operation-3",
                    "file_move_skipped",
                    "C:/Test/c.txt",
                    reason="File is no longer valid."
                )
            ],
            status="completed_with_errors"
        )

        self.write_records(records)

        operation = read_operations(self.history_path)[0]

        self.assertEqual(operation["successful_count"], 1)
        self.assertEqual(operation["failed_count"], 1)
        self.assertEqual(operation["skipped_count"], 1)
        self.assertEqual(operation["remaining_count"], 1)
        self.assertTrue(operation["rollback_available"])

    # --------------------------------------------------
    # FULLY ROLLED BACK
    # --------------------------------------------------

    def test_fully_rolled_back_operation(self):

        records = self.create_operation(
            "operation-4",
            "C:/Test",
            [
                self.create_file_event(
                    "operation-4",
                    "file_move_completed",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt"
                ),
                self.create_file_event(
                    "operation-4",
                    "file_move_rolled_back",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt"
                )
            ]
        )

        self.write_records(records)

        operation = read_operations(self.history_path)[0]

        self.assertEqual(operation["successful_count"], 1)
        self.assertEqual(operation["rolled_back_count"], 1)
        self.assertEqual(operation["remaining_count"], 0)
        self.assertEqual(operation["rollback_status"], "rolled_back")
        self.assertFalse(operation["rollback_available"])

    # --------------------------------------------------
    # PARTIALLY ROLLED BACK
    # --------------------------------------------------

    def test_partially_rolled_back_operation(self):

        records = self.create_operation(
            "operation-5",
            "C:/Test",
            [
                self.create_file_event(
                    "operation-5",
                    "file_move_completed",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt"
                ),
                self.create_file_event(
                    "operation-5",
                    "file_move_completed",
                    "C:/Test/b.txt",
                    "C:/Test/documents/b.txt"
                ),
                self.create_file_event(
                    "operation-5",
                    "file_move_rolled_back",
                    "C:/Test/a.txt",
                    "C:/Test/documents/a.txt"
                )
            ]
        )

        self.write_records(records)

        operation = read_operations(self.history_path)[0]

        self.assertEqual(operation["successful_count"], 2)
        self.assertEqual(operation["rolled_back_count"], 1)
        self.assertEqual(operation["remaining_count"], 1)
        self.assertEqual(
            operation["rollback_status"],
            "partially_rolled_back"
        )
        self.assertTrue(operation["rollback_available"])

    # --------------------------------------------------
    # SOURCE FOLDER FILTER
    # --------------------------------------------------

    def test_source_folder_filter(self):

        records = []

        records.extend(
            self.create_operation(
                "operation-6",
                "C:/Test/A",
                []
            )
        )

        records.extend(
            self.create_operation(
                "operation-7",
                "C:/Test/B",
                []
            )
        )

        self.write_records(records)

        operations = read_operations(
            self.history_path,
            source_folder="C:/Test/A"
        )

        self.assertEqual(len(operations), 1)
        self.assertEqual(
            operations[0]["operation_id"],
            "operation-6"
        )

    # --------------------------------------------------
    # OPERATION LIMIT
    # --------------------------------------------------

    def test_limit_counts_operations(self):

        records = []

        for index in range(3):

            records.extend(
                self.create_operation(
                    f"operation-{index}",
                    "C:/Test",
                    []
                )
            )

        self.write_records(records)

        operations = read_operations(
            self.history_path,
            limit=2
        )

        self.assertEqual(len(operations), 2)

    # --------------------------------------------------
    # INVALID LIMIT
    # --------------------------------------------------

    def test_invalid_limit(self):

        with self.assertRaises(ValueError):
            read_operations(
                self.history_path,
                limit=0
            )


if __name__ == "__main__":
    unittest.main()
