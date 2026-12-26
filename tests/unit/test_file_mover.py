import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from organizer.file_mover import (
    calculate_hash,
    create_destination,
    get_unique_path,
    move_file,
    verify_source,
)


class TestFileMover(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source_folder = self.root / "source"
        self.destination_folder = self.root / "destination"

        self.source_folder.mkdir()
        self.destination_folder.mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_file_info(self, file_path, **extra):
        stats = file_path.stat()

        return {
            "path": file_path,
            "size": stats.st_size,
            "mtime": stats.st_mtime_ns,
            **extra,
        }

    def test_create_category_destination(self):
        destinations = create_destination(
            self.destination_folder,
            [{"category": "documents"}],
        )

        expected = self.destination_folder / "documents"

        self.assertEqual(destinations["documents"], expected)
        self.assertTrue(expected.is_dir())

    def test_create_custom_destination(self):
        custom_folder = self.root / "custom"

        destinations = create_destination(
            self.destination_folder,
            [{"destination_path": custom_folder}],
        )

        resolved = custom_folder.resolve()

        self.assertIn(str(resolved), destinations)
        self.assertTrue(resolved.is_dir())

    def test_create_destination_rejects_missing_category(self):
        with self.assertRaises(ValueError):
            create_destination(self.destination_folder, [{}])

    def test_create_destination_rejects_invalid_category(self):
        with self.assertRaises(ValueError):
            create_destination(
                self.destination_folder,
                [{"category": "invalid"}],
            )

    def test_get_unique_path(self):
        existing = self.destination_folder / "report.txt"
        existing.write_text("old", encoding="utf-8")

        result = get_unique_path(
            self.destination_folder,
            "report.txt",
        )

        self.assertEqual(
            result,
            self.destination_folder / "report (1).txt",
        )

    def test_get_unique_path_rejects_missing_destination(self):
        missing = self.root / "missing"

        with self.assertRaises(FileNotFoundError):
            get_unique_path(missing, "file.txt")

    def test_calculate_hash(self):
        file_path = self.source_folder / "hash.txt"
        content = b"SmartFile Organizer"

        file_path.write_bytes(content)

        expected = hashlib.sha256(content).hexdigest()

        self.assertEqual(calculate_hash(file_path), expected)

    def test_verify_source_accepts_unchanged_file(self):
        file_path = self.source_folder / "valid.txt"
        file_path.write_text("original", encoding="utf-8")

        file_info = self.create_file_info(file_path)

        verify_source(file_info, file_path)

    def test_verify_source_rejects_changed_size(self):
        file_path = self.source_folder / "changed.txt"
        file_path.write_text("original", encoding="utf-8")

        file_info = self.create_file_info(file_path)
        file_path.write_text("content has changed", encoding="utf-8")

        with self.assertRaises(OSError):
            verify_source(file_info, file_path)

    def test_verify_source_rejects_changed_mtime(self):
        file_path = self.source_folder / "mtime.txt"
        file_path.write_text("same size", encoding="utf-8")

        file_info = self.create_file_info(file_path)

        file_path.write_text("same size", encoding="utf-8")
        file_path.touch()

        os.utime(
            file_path,
            ns=(
                file_path.stat().st_atime_ns,
                file_info["mtime"] + 2_000_000_000,
            ),
        )

        with self.assertRaises(OSError):
            verify_source(file_info, file_path)

    def test_move_file_to_category(self):
        source = self.source_folder / "document.txt"
        source.write_text("document content", encoding="utf-8")

        destinations = {
            "documents": self.destination_folder,
        }

        file_info = self.create_file_info(
            source,
            category="documents",
        )

        result = move_file(file_info, destinations)

        self.assertTrue(result.is_file())
        self.assertEqual(
            result.read_text(encoding="utf-8"),
            "document content",
        )
        self.assertFalse(source.exists())

    def test_move_file_preserves_existing_destination(self):
        source = self.source_folder / "report.txt"
        source.write_text("new content", encoding="utf-8")

        existing = self.destination_folder / "report.txt"
        existing.write_text("old content", encoding="utf-8")

        destinations = {"documents": self.destination_folder}

        file_info = self.create_file_info(
            source,
            category="documents",
        )

        result = move_file(file_info, destinations)

        self.assertEqual(result.name, "report (1).txt")
        self.assertEqual(
            existing.read_text(encoding="utf-8"),
            "old content",
        )
        self.assertEqual(
            result.read_text(encoding="utf-8"),
            "new content",
        )

    def test_move_file_rejects_missing_source(self):
        missing = self.source_folder / "missing.txt"

        with self.assertRaises(FileNotFoundError):
            move_file(
                {"path": missing, "category": "documents"},
                {"documents": self.destination_folder},
            )

    def test_move_file_rejects_missing_destination_category(self):
        source = self.source_folder / "file.txt"
        source.write_text("content", encoding="utf-8")

        with self.assertRaises(ValueError):
            move_file(
                {"path": source, "category": "documents"},
                {},
            )

    def test_move_file_rejects_same_folder(self):
        source = self.source_folder / "file.txt"
        source.write_text("content", encoding="utf-8")

        with self.assertRaises(ValueError):
            move_file(
                {"path": source, "category": "documents"},
                {"documents": self.source_folder},
            )

    def test_move_file_across_devices(self):
        source = self.source_folder / "document.txt"
        source.write_text("document content", encoding="utf-8")

        destinations = {"documents": self.destination_folder}
        file_info = self.create_file_info(
            source,
            category="documents",
        )

        original_stat = Path.stat

        def mocked_stat(path, *args, **kwargs):
            result = original_stat(path, *args, **kwargs)

            if path == source.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 1,
                    },
                )()

            if path == self.destination_folder.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 2,
                    },
                )()

            return result

        with patch.object(Path, "stat", mocked_stat):
            result = move_file(file_info, destinations)

        self.assertTrue(result.is_file())
        self.assertEqual(
            result.read_text(encoding="utf-8"),
            "document content",
        )
        self.assertFalse(source.exists())
        self.assertEqual(
            list(self.destination_folder.iterdir()),
            [result],
        )

    def test_move_file_across_devices_cleans_temp_on_hash_failure(self):
        source = self.source_folder / "document.txt"
        source.write_text("document content", encoding="utf-8")

        destinations = {"documents": self.destination_folder}
        file_info = self.create_file_info(
            source,
            category="documents",
        )

        original_stat = Path.stat

        def mocked_stat(path, *args, **kwargs):
            result = original_stat(path, *args, **kwargs)

            if path == source.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 1,
                    },
                )()

            if path == self.destination_folder.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 2,
                    },
                )()

            return result

        with (
            patch.object(Path, "stat", mocked_stat),
            patch(
                "organizer.file_mover.calculate_hash",
                side_effect=["source-hash", "different-hash"],
            ),
        ):
            with self.assertRaises(OSError):
                move_file(file_info, destinations)

        self.assertTrue(source.exists())
        self.assertEqual(
            list(self.destination_folder.iterdir()),
            [],
        )

    def test_move_file_cleans_target_when_source_unlink_fails(self):
        source = self.source_folder / "document.txt"
        source.write_text("document content", encoding="utf-8")

        destinations = {"documents": self.destination_folder}
        file_info = self.create_file_info(
            source,
            category="documents",
        )

        original_unlink = Path.unlink

        def selective_unlink(path, *args, **kwargs):
            if path == source.resolve():
                raise OSError("Simulated source unlink failure")

            return original_unlink(path, *args, **kwargs)

        with patch.object(
            Path,
            "unlink",
            autospec=True,
            side_effect=selective_unlink,
        ):
            with self.assertRaises(OSError):
                move_file(file_info, destinations)

        self.assertTrue(source.exists())
        self.assertEqual(
            list(self.destination_folder.iterdir()),
            [],
        )

    def test_move_file_across_devices_cleans_target_when_source_unlink_fails(self):
        source = self.source_folder / "document.txt"
        source.write_text("document content", encoding="utf-8")

        destinations = {"documents": self.destination_folder}
        file_info = self.create_file_info(
            source,
            category="documents",
        )

        original_stat = Path.stat
        original_unlink = Path.unlink

        def mocked_stat(path, *args, **kwargs):
            result = original_stat(path, *args, **kwargs)

            if path == source.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 1,
                    },
                )()

            if path == self.destination_folder.resolve():
                return type(
                    "MockStat",
                    (),
                    {
                        **{
                            name: getattr(result, name)
                            for name in dir(result)
                            if not name.startswith("_")
                        },
                        "st_dev": 2,
                    },
                )()

            return result

        def selective_unlink(path, *args, **kwargs):
            if path == source.resolve():
                raise OSError("Simulated source unlink failure")

            return original_unlink(path, *args, **kwargs)

        with (
            patch.object(Path, "stat", mocked_stat),
            patch.object(
                Path,
                "unlink",
                autospec=True,
                side_effect=selective_unlink,
            ),
        ):
            with self.assertRaises(OSError):
                move_file(file_info, destinations)

        self.assertTrue(source.exists())
        self.assertEqual(
            list(self.destination_folder.iterdir()),
            [],
        )


if __name__ == "__main__":
    unittest.main()
