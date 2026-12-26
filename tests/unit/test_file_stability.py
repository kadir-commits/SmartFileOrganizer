
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from organizer.file_validator import (
    check_file_stability,
    verify_file_stability,
)


class TestFileStability(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "test.txt"
        self.file_path.write_text("first content", encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_check_file_stability_records_file_information(self):
        with patch("organizer.file_validator.time.monotonic", return_value=100):
            file_info = check_file_stability(self.file_path)

        self.assertIsNotNone(file_info)
        self.assertEqual(file_info["path"], self.file_path)
        self.assertEqual(file_info["size"], self.file_path.stat().st_size)
        self.assertEqual(file_info["mtime"], self.file_path.stat().st_mtime_ns)
        self.assertEqual(file_info["check_at"], 105)

    def test_check_file_stability_returns_none_for_missing_file(self):
        missing_path = Path(self.temp_dir.name) / "missing.txt"

        self.assertIsNone(check_file_stability(missing_path))

    def test_verify_returns_not_due_before_check_time(self):
        file_info = check_file_stability(self.file_path)
        file_info["check_at"] = 105

        with patch("organizer.file_validator.time.monotonic", return_value=104):
            result = verify_file_stability(file_info)

        self.assertEqual(result, "not_due")

    def test_verify_returns_stable_when_file_has_not_changed(self):
        file_info = check_file_stability(self.file_path)
        file_info["check_at"] = 0

        with patch("organizer.file_validator.time.monotonic", return_value=200):
            result = verify_file_stability(file_info)

        self.assertEqual(result, "stable")

    def test_verify_returns_changed_and_updates_file_information(self):
        with patch("organizer.file_validator.time.monotonic", return_value=100):
            file_info = check_file_stability(self.file_path)

        original_size = file_info["size"]

        self.file_path.write_text(
            "updated content with more data",
            encoding="utf-8",
        )

        with patch("organizer.file_validator.time.monotonic", return_value=105):
            result = verify_file_stability(file_info)

        self.assertEqual(result, "changed")
        self.assertNotEqual(file_info["size"], original_size)
        self.assertEqual(file_info["size"], self.file_path.stat().st_size)
        self.assertEqual(file_info["mtime"], self.file_path.stat().st_mtime_ns)
        self.assertEqual(file_info["check_at"], 110)

    def test_verify_returns_missing_when_file_is_deleted(self):
        file_info = check_file_stability(self.file_path)
        file_info["check_at"] = 0
        self.file_path.unlink()

        with patch("organizer.file_validator.time.monotonic", return_value=200):
            result = verify_file_stability(file_info)

        self.assertEqual(result, "missing")


if __name__ == "__main__":
    unittest.main()
