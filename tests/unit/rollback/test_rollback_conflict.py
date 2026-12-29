
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import core.rollback_protection as protection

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

    def test_partial_rollback_can_be_retried(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            protection_path = root / "rollback_protection.json"

            with patch.object(
                    protection,
                    "ROLLBACK_PROTECTION_PATH",
                    protection_path
            ):
                protection.initialize_protection_file()

                operation_id = "partial-rollback-operation"

                history_path = root / "history.jsonl"

                # Üç dosyanın kaynak ve hedef yolları.
                files = []

                category = root / "documents"
                category.mkdir()

                for index in range(1, 4):
                    source = root / f"file_{index}.txt"
                    destination = category / f"file_{index}.txt"

                    content = f"FILE CONTENT {index}".encode()

                    destination.write_bytes(content)

                    files.append({
                        "source": source,
                        "destination": destination,
                        "hash": self.calculate_hash(destination),
                        "content": content
                    })

                # İlk dosyanın kaynak konumunda kullanıcı dosyası var.
                conflict_source = files[0]["source"]

                conflict_source.write_text(
                    "USER EXISTING FILE",
                    encoding="utf-8"
                )

                original_conflict_content = conflict_source.read_bytes()

                records = [
                    {
                        "operation_id": operation_id,
                        "event": "operation_started",
                        "source_folder": str(root)
                    }
                ]

                for item in files:
                    records.append({
                        "operation_id": operation_id,
                        "event": "file_move_completed",
                        "source_path": str(item["source"]),
                        "destination_path": str(item["destination"]),
                        "sha256": item["hash"]
                    })

                records.append({
                    "operation_id": operation_id,
                    "event": "operation_finished",
                    "status": "completed"
                })

                with history_path.open("w", encoding="utf-8") as file:
                    for record in records:
                        file.write(
                            json.dumps(record, ensure_ascii=False) + "\n"
                        )

                # İLK ROLLBACK
                first_result = rollback_operation(
                    operation_id,
                    history_path
                )

                # İki dosya geri yüklenmeli, biri çakışmalı.
                self.assertEqual(len(first_result["successful"]), 2)
                self.assertEqual(len(first_result["failed"]), 1)

                self.assertEqual(
                    conflict_source.read_bytes(),
                    original_conflict_content
                )

                for item in files[1:]:
                    self.assertTrue(item["source"].is_file())
                    self.assertFalse(item["destination"].exists())
                    self.assertEqual(
                        item["source"].read_bytes(),
                        item["content"]
                    )

                # Çakışmaya neden olan kullanıcı dosyasını kaldır.
                conflict_source.unlink()

                # İKİNCİ ROLLBACK
                second_result = rollback_operation(
                    operation_id,
                    history_path
                )

                # Daha önce tamamlanan dosyalar tekrar işlenmemeli.
                self.assertEqual(second_result["failed"], [])
                self.assertEqual(len(second_result["successful"]), 1)

                self.assertEqual(
                    second_result["successful"],
                    [str(conflict_source)]
                )

                # Üç dosya da doğru şekilde geri yüklenmiş olmalı.
                for item in files:
                    self.assertTrue(item["source"].is_file())
                    self.assertFalse(item["destination"].exists())

                    self.assertEqual(
                        item["source"].read_bytes(),
                        item["content"]
                    )


if __name__ == "__main__":
    unittest.main()
