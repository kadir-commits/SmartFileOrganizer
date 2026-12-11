
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from core.engine import OrganizerEngine
from core.rollback_protection import (
    add_protected_file,
    initialize_protection_file
)


class TestEngineRollbackProtection(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.source_folder = self.root / "source"
        self.source_folder.mkdir()

        self.history_path = self.root / "history.jsonl"
        self.protection_path = self.root / "rollback_protection.json"

        self.protection_patch = patch(
            "core.rollback_protection.ROLLBACK_PROTECTION_PATH",
            self.protection_path
        )
        self.protection_patch.start()

        initialize_protection_file()

        # Engine'in diğer bileşenlerini başlatmadan
        # yalnızca _process_task metodunu test ediyoruz.
        self.engine = OrganizerEngine.__new__(OrganizerEngine)
        self.engine.source_folder = self.source_folder.resolve()
        self.engine.history_path = self.history_path

    def tearDown(self):
        self.protection_patch.stop()
        self.temp_dir.cleanup()

    def test_protected_file_is_not_moved(self):
        # Test dosyasını oluştur.
        file_path = self.source_folder / "protected.txt"
        original_content = "Rollback ile geri getirilen dosya."

        file_path.write_text(original_content, encoding="utf-8")

        # Dosyanın hash değerini hesapla.
        import hashlib

        file_hash = hashlib.sha256(
            file_path.read_bytes()
        ).hexdigest()

        # Dosyayı rollback korumasına ekle.
        add_protected_file(
            file_path,
            file_hash,
            "rollback-operation"
        )

        task = {
            "path": str(file_path),
            "operation_id": "engine-test-operation",
            "category": "documents"
        }

        # Engine dosyayı işlemeye çalışsın.
        result = self.engine._process_task(task)

        # Dosya taşınmamalı.
        self.assertEqual(result, "skipped")
        self.assertTrue(file_path.exists())
        self.assertEqual(
            file_path.read_text(encoding="utf-8"),
            original_content
        )

        # Hedef klasör oluşturulmamalı.
        self.assertFalse(
            (self.source_folder / "documents").exists()
        )

        # History kaydında koruma nedeniyle atlandığı görülmeli.
        history = self.history_path.read_text(encoding="utf-8")

        self.assertIn("file_move_skipped", history)
        self.assertIn("File is protected by rollback.", history)


if __name__ == "__main__":
    unittest.main()
