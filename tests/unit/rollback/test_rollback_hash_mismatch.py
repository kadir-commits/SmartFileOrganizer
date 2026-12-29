
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from organizer.rollback import rollback_operation


class TestRollbackHashMismatch(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_modified_destination_is_preserved(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            operation_id = "hash-mismatch-test"

            source = root / "hash_test.txt"

            category = root / "documents"
            category.mkdir()

            destination = category / "hash_test.txt"

            # Uygulamanın taşıdığı ilk dosya.
            destination.write_text(
                "ORIGINAL FILE CONTENT",
                encoding="utf-8"
            )

            original_hash = self.calculate_hash(destination)

            # Dosya taşındıktan sonra içeriği değiştiriliyor.
            destination.write_text(
                "MODIFIED FILE CONTENT",
                encoding="utf-8"
            )

            modified_content = destination.read_bytes()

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
                    "sha256": original_hash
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

            print("\nHASH UYUŞMAZLIĞI TESTİ BAŞLIYOR")

            result = rollback_operation(
                operation_id,
                history_path
            )

            print(result)

            # Rollback reddedilmeli.
            self.assertEqual(result["successful"], [])
            self.assertEqual(len(result["failed"]), 1)

            # Kaynak dosya oluşturulmamalı.
            self.assertFalse(source.exists())

            # Hedef dosya korunmalı.
            self.assertTrue(destination.is_file())

            self.assertEqual(
                destination.read_bytes(),
                modified_content
            )

            # Değiştirilen içerik gerçekten farklı olmalı.
            self.assertNotEqual(
                self.calculate_hash(destination),
                original_hash
            )

            print("\nHASH UYUŞMAZLIĞI TESTİ BAŞARILI!")

    def test_rollback_can_be_retried_after_hash_mismatch_is_resolved(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            operation_id = "hash-mismatch-retry-test"

            source = root / "hash_test.txt"

            category = root / "documents"
            category.mkdir()

            destination = category / "hash_test.txt"

            original_content = b"ORIGINAL FILE CONTENT"
            modified_content = b"MODIFIED FILE CONTENT"

            destination.write_bytes(original_content)

            original_hash = self.calculate_hash(destination)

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
                    "sha256": original_hash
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

            # Dosya değiştiriliyor.
            destination.write_bytes(modified_content)

            # İlk rollback reddedilmeli.
            first_result = rollback_operation(
                operation_id,
                history_path
            )

            self.assertEqual(first_result["successful"], [])
            self.assertEqual(len(first_result["failed"]), 1)

            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), modified_content)

            # Dosyanın orijinal içeriği geri getiriliyor.
            destination.write_bytes(original_content)

            # İkinci rollback deneniyor.
            second_result = rollback_operation(
                operation_id,
                history_path
            )

            self.assertEqual(second_result["failed"], [])
            self.assertEqual(second_result["successful"], [str(source)])

            self.assertTrue(source.is_file())
            self.assertEqual(source.read_bytes(), original_content)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
