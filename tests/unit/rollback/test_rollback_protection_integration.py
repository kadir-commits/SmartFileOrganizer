
import hashlib
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import core.rollback_protection as protection

from organizer.rollback import rollback_operation


class TestRollbackProtectionIntegration(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.protection_path = (
            self.root / "rollback_protection.json"
        )

        self.patcher = patch.object(
            protection,
            "ROLLBACK_PROTECTION_PATH",
            self.protection_path
        )

        self.patcher.start()

        protection.initialize_protection_file()

    def tearDown(self):
        self.patcher.stop()
        self.temp_dir.cleanup()

    def calculate_hash(self, path: Path) -> str:
        sha256 = hashlib.sha256()

        with path.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                sha256.update(chunk)

        return sha256.hexdigest()

    def create_history(
        self,
        operation_id: str,
        source: Path,
        destination: Path,
        expected_hash: str,
        history_path: Path
    ):
        records = [
            {
                "operation_id": operation_id,
                "event": "operation_started",
                "source_folder": str(self.root)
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

    def test_successful_rollback_creates_protection(self):

        operation_id = "protection-integration-test"

        source = self.root / "protected_file.txt"

        category = self.root / "documents"
        category.mkdir()

        destination = category / "protected_file.txt"

        destination.write_text(
            "ROLLBACK PROTECTION TEST",
            encoding="utf-8"
        )

        expected_hash = self.calculate_hash(destination)

        history_path = self.root / "history.jsonl"

        self.create_history(
            operation_id,
            source,
            destination,
            expected_hash,
            history_path
        )

        result = rollback_operation(
            operation_id,
            history_path
        )

        # Rollback başarılı olmalı.
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["successful"], [str(source)])

        # Dosya eski konumuna dönmüş olmalı.
        self.assertTrue(source.is_file())
        self.assertFalse(destination.exists())

        self.assertEqual(
            self.calculate_hash(source),
            expected_hash
        )

        # Geri alınan dosya koruma listesinde bulunmalı.
        self.assertTrue(
            protection.is_file_protected(
                source,
                expected_hash
            )
        )

        # Koruma kaydı doğru operation_id taşımalı.
        with self.protection_path.open(
            "r",
            encoding="utf-8"
        ) as file:
            records = json.load(file)

        self.assertEqual(
            len(records["protected_files"]),
            1
        )

        protection_record = records["protected_files"][0]

        self.assertEqual(
            protection_record["operation_id"],
            operation_id
        )

        self.assertEqual(
            protection_record["sha256"],
            expected_hash
        )

    def test_failed_rollback_does_not_create_protection(self):

        operation_id = "failed-protection-test"

        source = self.root / "failed_file.txt"

        category = self.root / "documents"
        category.mkdir()

        destination = category / "failed_file.txt"

        destination.write_text(
            "ORIGINAL CONTENT",
            encoding="utf-8"
        )

        expected_hash = self.calculate_hash(destination)

        # Taşıma sonrasında dosyanın değişmesini simüle et.
        destination.write_text(
            "MODIFIED CONTENT",
            encoding="utf-8"
        )

        history_path = self.root / "history.jsonl"

        self.create_history(
            operation_id,
            source,
            destination,
            expected_hash,
            history_path
        )

        result = rollback_operation(
            operation_id,
            history_path
        )

        # Rollback başarısız olmalı.
        self.assertEqual(result["successful"], [])
        self.assertEqual(len(result["failed"]), 1)

        # Kaynak oluşturulmamalı, hedef korunmalı.
        self.assertFalse(source.exists())
        self.assertTrue(destination.is_file())

        # Başarısız işlem koruma kaydı oluşturmamalı.
        with self.protection_path.open(
            "r",
            encoding="utf-8"
        ) as file:
            records = json.load(file)

        self.assertEqual(
            records["protected_files"],
            []
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
