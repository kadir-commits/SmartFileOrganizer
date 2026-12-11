
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from organizer.rollback import rollback_operation


class TestRollbackConflict(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_existing_source_file_is_preserved(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            operation_id = "conflict-test-operation"

            source = root / "conflict_test.txt"

            category = root / "documents"
            category.mkdir()

            destination = category / "conflict_test.txt"

            # Kullanıcının önceden var olan dosyası.
            source.write_text(
                "KULLANICININ MEVCUT DOSYASI",
                encoding="utf-8"
            )

            # Uygulamanın daha önce taşıdığı dosya.
            destination.write_text(
                "UYGULAMANIN TASIDIGI DOSYA",
                encoding="utf-8"
            )

            original_source_content = source.read_bytes()
            original_destination_content = destination.read_bytes()

            expected_hash = self.calculate_hash(destination)

            history_path = root / "history.jsonl"

            records = [
                {
                    "operation_id": operation_id,
                    "event": "operation_started",
                    "source_folder": str(root)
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

            with history_path.open("w", encoding="utf-8") as file:
                for record in records:
                    file.write(
                        json.dumps(record, ensure_ascii=False) + "\n"
                    )

            print("\nKAYNAK ÇAKIŞMASI TESTİ BAŞLIYOR")

            result = rollback_operation(
                operation_id,
                history_path
            )

            print(result)

            # Rollback başarılı olmamalı.
            self.assertEqual(result["successful"], [])

            self.assertEqual(len(result["failed"]), 1)

            # Kullanıcının dosyası korunmalı.
            self.assertTrue(source.is_file())

            self.assertEqual(
                source.read_bytes(),
                original_source_content
            )

            # Uygulamanın taşıdığı dosya da korunmalı.
            self.assertTrue(destination.is_file())

            self.assertEqual(
                destination.read_bytes(),
                original_destination_content
            )

            print("\nKAYNAK ÇAKIŞMASI TESTİ BAŞARILI!")


if __name__ == "__main__":
    unittest.main()
