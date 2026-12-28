
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from organizer.rollback import rollback_operation


class TestRollbackSourceCollision(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_two_operations_with_same_source_path_restore_to_unique_names(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            source = root / "Dosya.rar"

            category = root / "archives"
            category.mkdir()

            first_destination = category / "Dosya.rar"
            second_destination = category / "Dosya (1).rar"

            first_content = b"FIRST FILE CONTENT"
            second_content = b"SECOND FILE CONTENT"

            first_destination.write_bytes(first_content)
            second_destination.write_bytes(second_content)

            history_path = root / "history.jsonl"

            operations = [
                {
                    "operation_id": "first-operation",
                    "destination": first_destination,
                },
                {
                    "operation_id": "second-operation",
                    "destination": second_destination,
                },
            ]

            with history_path.open("w", encoding="utf-8") as file:
                for operation in operations:
                    destination = operation["destination"]

                    records = [
                        {
                            "operation_id": operation["operation_id"],
                            "event": "operation_started",
                            "source_folder": str(root),
                        },
                        {
                            "operation_id": operation["operation_id"],
                            "event": "file_move_completed",
                            "source_path": str(source),
                            "destination_path": str(destination),
                            "sha256": self.calculate_hash(destination),
                        },
                        {
                            "operation_id": operation["operation_id"],
                            "event": "operation_finished",
                            "status": "completed",
                        },
                    ]

                    for record in records:
                        file.write(json.dumps(record) + "\n")

            # İlk işlem normal adına geri dönmeli.
            first_result = rollback_operation(
                "first-operation",
                history_path,
            )

            self.assertEqual(first_result["failed"], [])
            self.assertEqual(first_result["successful"], [str(source)])
            self.assertEqual(source.read_bytes(), first_content)

            # İkinci işlem aynı kaynak yolunu kullanamaz.
            # Bu nedenle Dosya (1).rar adına geri dönmeli.
            second_result = rollback_operation(
                "second-operation",
                history_path,
            )

            second_restored_path = root / "Dosya (1).rar"

            self.assertEqual(second_result["failed"], [])
            self.assertEqual(
                second_result["successful"],
                [str(second_restored_path)],
            )

            self.assertEqual(source.read_bytes(), first_content)
            self.assertEqual(
                second_restored_path.read_bytes(),
                second_content,
            )

            self.assertFalse(first_destination.exists())
            self.assertFalse(second_destination.exists())


if __name__ == "__main__":
    unittest.main()
