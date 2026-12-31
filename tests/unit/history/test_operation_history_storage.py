import json
import tempfile
import unittest

from pathlib import Path

from core.history_manager import (
    create_operation,
    record_event,
    get_operation_history_path
)
class TestOperationHistoryStorage(unittest.TestCase):

    def test_new_operation_uses_separate_history_file(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            history_path = root / "history.jsonl"

            legacy_record = {
                "operation_id": "legacy-operation",
                "event": "operation_started"
            }

            history_path.write_text(
                json.dumps(legacy_record) + "\n",
                encoding="utf-8"
            )

            original_legacy_content = history_path.read_text(
                encoding="utf-8"
            )

            operation = create_operation(
                root,
                history_path
            )

            operation_id = operation["operation_id"]

            record_event(
                operation_id,
                "file_move_completed",
                history_path,
                source_path=str(root / "example.txt")
            )

            operation_history_path = get_operation_history_path(
                operation_id,
                history_path
            )

            self.assertTrue(operation_history_path.is_file())

            records = [
                json.loads(line)
                for line in operation_history_path.read_text(
                    encoding="utf-8"
                ).splitlines()
            ]

            self.assertEqual(
                [record["event"] for record in records],
                [
                    "operation_started",
                    "file_move_completed"
                ]
            )

            self.assertTrue(
                all(
                    record["operation_id"] == operation_id
                    for record in records
                )
            )

            self.assertEqual(
                history_path.read_text(encoding="utf-8"),
                original_legacy_content
            )