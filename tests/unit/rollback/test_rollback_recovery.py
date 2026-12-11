
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from organizer.rollback import rollback_operation


class TestRollbackRecovery(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        sha256 = hashlib.sha256()

        with path.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                sha256.update(chunk)

        return sha256.hexdigest()

    def create_interrupted_rollback(
        self,
        root: Path,
        destination_still_exists: bool
    ):
        operation_id = "recovery-test-operation"

        source = root / "recovery_test.txt"

        category_folder = root / "documents"
        category_folder.mkdir()

        destination = category_folder / "recovery_test.txt"

        temporary = root / ".rollback_recovery_test.tmp"

        content = b"SMART FILE ORGANIZER RECOVERY TEST"

        # Hedef dosyayı oluştur.
        destination.write_bytes(content)

        expected_hash = self.calculate_hash(destination)

        # Rollback sırasında oluşturulmuş geçici dosyayı simüle et.
        temporary.write_bytes(content)

        # os.link ile kaynak dosyayı oluştur.
        # İki yol aynı dosya nesnesini gösterecek.
        os.link(temporary, source)

        # İkinci kesinti senaryosunda hedef dosya zaten silinmiş.
        if not destination_still_exists:
            destination.unlink()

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
            }
        ]

        with history_path.open("w", encoding="utf-8") as file:
            for record in records:
                file.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

        return (
            operation_id,
            source,
            destination,
            temporary,
            history_path,
            expected_hash
        )

    def test_recovery_after_source_created(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            scenarios = [
                (True, "Hedef dosya hâlâ mevcut"),
                (False, "Hedef dosya zaten silinmiş")
            ]

            for index, (destination_exists, description) in enumerate(
                scenarios
            ):

                with self.subTest(scenario=description):

                    test_root = root / f"scenario_{index}"
                    test_root.mkdir()

                    (
                        operation_id,
                        source,
                        destination,
                        temporary,
                        history_path,
                        expected_hash
                    ) = self.create_interrupted_rollback(
                        test_root,
                        destination_exists
                    )

                    # Kesinti öncesi durumun doğru olduğunu doğrula.
                    self.assertTrue(source.exists())
                    self.assertTrue(temporary.exists())

                    self.assertTrue(
                        os.path.samefile(source, temporary)
                    )

                    print(f"\nRECOVERY SENARYOSU: {description}")

                    result = rollback_operation(
                        operation_id,
                        history_path
                    )

                    print(result)

                    # Recovery başarılı olmalı.
                    self.assertEqual(result["failed"], [])

                    self.assertEqual(
                        result["successful"],
                        [str(source)]
                    )

                    # Kaynak dosya korunmalı.
                    self.assertTrue(source.is_file())

                    self.assertEqual(
                        self.calculate_hash(source),
                        expected_hash
                    )

                    # Hedef dosya artık bulunmamalı.
                    self.assertFalse(destination.exists())

                    # Geçici dosya temizlenmeli.
                    self.assertFalse(temporary.exists())

            print("\nRECOVERY TESTİ BAŞARILI!")


if __name__ == "__main__":
    unittest.main()
