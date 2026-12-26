
import json
import tempfile
import unittest

from pathlib import Path

from core.history_manager import (
    read_history_records,
    load_all_history_records
)


class TestHistoryRecords(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.history_path = self.root / "history.jsonl"

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_raw(self, content):
        self.history_path.write_text(
            content,
            encoding="utf-8"
        )

    def write_records(self, records):
        with self.history_path.open(
            "w",
            encoding="utf-8"
        ) as file:
            for record in records:
                file.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

    def create_record(self, operation_id, event, timestamp, **details):
        return {
            "operation_id": operation_id,
            "event": event,
            "timestamp": timestamp,
            **details
        }

    def test_missing_history_file_returns_empty_list(self):
        result = read_history_records(self.history_path)

        self.assertEqual(result, [])

    def test_load_all_records(self):
        records = [
            self.create_record(
                "op-1", "event_a", "2026-12-01T10:00:00"
            ),
            self.create_record(
                "op-2", "event_b", "2026-12-02T10:00:00"
            )
        ]

        self.write_records(records)

        result = load_all_history_records(self.history_path)

        self.assertEqual(len(result), 2)
        self.assertEqual(
            {record["operation_id"] for record in result},
            {"op-1", "op-2"}
        )

    def test_empty_and_invalid_json_lines_are_skipped(self):
        self.write_raw(
            '{"operation_id": "op-1", "event": "valid"}\n'
            '\n'
            'invalid-json\n'
            '[]\n'
            '{"operation_id": "op-2", "event": "valid"}\n'
        )

        result = load_all_history_records(self.history_path)

        self.assertEqual(len(result), 2)
        self.assertTrue(
            all(isinstance(record, dict) for record in result)
        )

    def test_records_are_sorted_newest_first(self):
        records = [
            self.create_record(
                "op-1", "event", "2026-12-01T10:00:00"
            ),
            self.create_record(
                "op-2", "event", "2026-12-03T10:00:00"
            ),
            self.create_record(
                "op-3", "event", "2026-12-02T10:00:00"
            )
        ]

        self.write_records(records)

        result = read_history_records(self.history_path)

        self.assertEqual(
            [record["operation_id"] for record in result],
            ["op-2", "op-3", "op-1"]
        )

    def test_limit_is_applied_after_sorting(self):
        records = [
            self.create_record(
                "op-1", "event", "2026-12-01T10:00:00"
            ),
            self.create_record(
                "op-2", "event", "2026-12-03T10:00:00"
            ),
            self.create_record(
                "op-3", "event", "2026-12-02T10:00:00"
            )
        ]

        self.write_records(records)

        result = read_history_records(
            self.history_path,
            limit=2
        )

        self.assertEqual(
            [record["operation_id"] for record in result],
            ["op-2", "op-3"]
        )

    def test_source_folder_filter(self):
        folder_a = self.root / "FolderA"
        folder_b = self.root / "FolderB"

        records = [
            self.create_record(
                "op-a",
                "operation_started",
                "2026-12-01T10:00:00",
                source_folder=str(folder_a)
            ),
            self.create_record(
                "op-a",
                "file_move_completed",
                "2026-12-01T10:01:00"
            ),
            self.create_record(
                "op-b",
                "operation_started",
                "2026-12-02T10:00:00",
                source_folder=str(folder_b)
            ),
            self.create_record(
                "op-b",
                "file_move_completed",
                "2026-12-02T10:01:00"
            )
        ]

        self.write_records(records)

        result = read_history_records(
            self.history_path,
            source_folder=str(folder_a)
        )

        self.assertEqual(len(result), 2)
        self.assertEqual(
            {record["operation_id"] for record in result},
            {"op-a"}
        )

    def test_invalid_limits_raise_value_error(self):
        for invalid_limit in (0, -1, True, 1.5, "10"):
            with self.subTest(limit=invalid_limit):
                with self.assertRaises(ValueError):
                    read_history_records(
                        self.history_path,
                        limit=invalid_limit
                    )


if __name__ == "__main__":
    unittest.main()
