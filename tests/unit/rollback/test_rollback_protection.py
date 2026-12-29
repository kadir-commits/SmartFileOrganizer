
import hashlib
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import core.rollback_protection as protection


class TestRollbackProtection(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.root = Path(self.temp_dir.name)

        self.protection_path = self.root / "rollback_protection.json"

        self.test_file = self.root / "protected_test.txt"

        self.test_file.write_text(
            "SMART FILE ORGANIZER TEST",
            encoding="utf-8"
        )

        self.operation_id = "protection-test-operation"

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

    def load_records(self):
        with self.protection_path.open(
            "r",
            encoding="utf-8"
        ) as file:
            return json.load(file)

    def test_add_protected_file(self):
        file_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            file_hash,
            self.operation_id
        )

        records = self.load_records()

        self.assertEqual(len(records["protected_files"]), 1)

        record = records["protected_files"][0]

        self.assertEqual(
            record["path"],
            str(self.test_file.resolve())
        )

        self.assertEqual(record["sha256"], file_hash.lower())

        self.assertEqual(
            record["operation_id"],
            self.operation_id
        )

    def test_is_file_protected(self):
        file_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            file_hash,
            self.operation_id
        )

        result = protection.is_file_protected(
            self.test_file,
            file_hash
        )

        self.assertTrue(result)

    def test_modified_file_removes_stale_protection(self):
        original_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            original_hash,
            self.operation_id
        )

        self.test_file.write_text(
            "MODIFIED FILE CONTENT",
            encoding="utf-8"
        )

        modified_hash = self.calculate_hash(self.test_file)

        self.assertNotEqual(original_hash, modified_hash)

        result = protection.is_file_protected(
            self.test_file,
            modified_hash
        )

        self.assertFalse(result)

        records = self.load_records()

        self.assertEqual(records["protected_files"], [])

    def test_remove_protected_file(self):
        file_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            file_hash,
            self.operation_id
        )

        protection.remove_protected_file(self.test_file)

        records = self.load_records()

        self.assertEqual(records["protected_files"], [])

        self.assertFalse(
            protection.is_file_protected(
                self.test_file,
                file_hash
            )
        )

    def test_same_path_replaces_existing_record(self):
        first_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            first_hash,
            "first-operation"
        )

        protection.add_protected_file(
            self.test_file,
            first_hash,
            "second-operation"
        )

        records = self.load_records()

        self.assertEqual(len(records["protected_files"]), 1)

        self.assertEqual(
            records["protected_files"][0]["operation_id"],
            "second-operation"
        )

    def test_nonexistent_protection_file_is_initialized(self):
        self.protection_path.unlink()

        protection.initialize_protection_file()

        self.assertTrue(self.protection_path.is_file())

        records = self.load_records()

        self.assertEqual(records, {"protected_files": []})

    def test_same_path_with_new_hash_replaces_existing_record(self):
        original_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            original_hash,
            "first-operation"
        )

        self.test_file.write_text(
            "NEW FILE CONTENT",
            encoding="utf-8"
        )

        new_hash = self.calculate_hash(self.test_file)

        self.assertNotEqual(original_hash, new_hash)

        protection.add_protected_file(
            self.test_file,
            new_hash,
            "second-operation"
        )

        records = self.load_records()

        self.assertEqual(len(records["protected_files"]), 1)

        record = records["protected_files"][0]

        self.assertEqual(record["sha256"], new_hash)
        self.assertEqual(
            record["operation_id"],
            "second-operation"
        )

        self.assertTrue(
            protection.is_file_protected(
                self.test_file,
                new_hash
            )
        )

    def test_different_paths_with_same_hash_are_independent(self):
        first_hash = self.calculate_hash(self.test_file)

        second_file = self.root / "second_file.txt"
        second_file.write_bytes(self.test_file.read_bytes())

        second_hash = self.calculate_hash(second_file)

        self.assertEqual(first_hash, second_hash)

        protection.add_protected_file(
            self.test_file,
            first_hash,
            "first-operation"
        )

        protection.add_protected_file(
            second_file,
            second_hash,
            "second-operation"
        )

        records = self.load_records()

        self.assertEqual(len(records["protected_files"]), 2)

        self.assertTrue(
            protection.is_file_protected(
                self.test_file,
                first_hash
            )
        )

        self.assertTrue(
            protection.is_file_protected(
                second_file,
                second_hash
            )
        )

        # İlk dosyanın korumasını kaldır.
        protection.remove_protected_file(self.test_file)

        self.assertFalse(
            protection.is_file_protected(
                self.test_file,
                first_hash
            )
        )

        self.assertTrue(
            protection.is_file_protected(
                second_file,
                second_hash
            )
        )

    def test_deleted_file_removes_stale_protection(self):
        file_hash = self.calculate_hash(self.test_file)

        protection.add_protected_file(
            self.test_file,
            file_hash,
            self.operation_id
        )

        self.test_file.unlink()

        result = protection.is_file_protected(
            self.test_file,
            file_hash
        )

        self.assertFalse(result)

        records = self.load_records()

        self.assertEqual(records["protected_files"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
