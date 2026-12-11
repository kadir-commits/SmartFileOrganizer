
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from organizer.rollback import rollback_operation


class TestRollbackTempCorruption(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_corrupted_temporary_file_is_rejected(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            operation_id = "temp-corruption-test"

            source = root / "corruption_test.txt"

            category = root / "documents"
            category.mkdir()

            destination = category / "corruption_test.txt"

            temporary = root / ".rollback_corruption.tmp"

            # Orijinal hedef dosya.
            destination.write_bytes(b"ORIGINAL CONTENT")

            expected_hash = self.calculate_hash(destination)

            # Bozuk geçici dosya.
            temporary.write_bytes(b"CORRUPTED CONTENT")

            # Önceki rollback'in başladığını simüle et.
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
                    "event": "file_move_rollback_started",
                    "source_path": str(source),
                    "destination_path": str(destination),
                    "temporary_path": str(temporary),
                    "sha256": expected_hash
                },
                {
                    "operation_id": operation_id,
                    "event": "operation_finished",
                    "status": "completed"
                },
            ]

            with history_path.open("w", encoding="utf-8") as file:
                for record in records:
                    file.write(
                        json.dumps(record, ensure_ascii=False) + "\n"
                    )

            original_destination = destination.read_bytes()
            original_temporary = temporary.read_bytes()

            print("\nGEÇİCİ DOSYA BOZULMA TESTİ BAŞLIYOR")

            result = rollback_operation(
                operation_id,
                history_path
            )

            print(result)

            # Rollback başarılı olmalı.
            self.assertEqual(len(result["successful"]), 1)
            self.assertEqual(result["failed"], [])

            # Kaynak dosya geri yüklenmiş olmalı.
            self.assertTrue(source.is_file())
            self.assertEqual(
                source.read_bytes(),
                original_destination
            )

            # Hedef dosya kaldırılmış olmalı.
            self.assertFalse(destination.exists())

            # Bozuk geçici dosya temizlenmiş olmalı.
            self.assertFalse(temporary.exists())

            # Geri yüklenen dosyanın hash değeri korunmalı.
            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

            print("\nGEÇİCİ DOSYA BOZULMA TESTİ BAŞARILI!")


if __name__ == "__main__":
    unittest.main()
