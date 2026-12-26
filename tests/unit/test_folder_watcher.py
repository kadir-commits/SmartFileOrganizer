
import tempfile
import unittest
from pathlib import Path
from threading import Event

from watchdog.events import (
    FileCreatedEvent,
    FileMovedEvent,
    DirCreatedEvent,
)

from monitoring.folder_watcher import FolderWatcher
from monitoring.event_handler import OrganizerEventHandler


class TestOrganizerEventHandler(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)
        self.detected_files = []

        self.handler = OrganizerEventHandler(
            self.folder,
            self.detected_files.append,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_created_file_is_detected(self):
        file_path = self.folder / "created.txt"
        file_path.write_text("content", encoding="utf-8")

        self.handler.on_created(FileCreatedEvent(str(file_path)))

        self.assertEqual(self.detected_files, [file_path.resolve()])

    def test_moved_file_uses_destination_path(self):
        source_path = self.folder / "source.tmp"
        destination_path = self.folder / "destination.txt"

        destination_path.write_text("content", encoding="utf-8")

        event = FileMovedEvent(
            str(source_path),
            str(destination_path),
        )

        self.handler.on_moved(event)

        self.assertEqual(
            self.detected_files,
            [destination_path.resolve()],
        )

    def test_ignored_files_and_directories(self):
        temporary_file = self.folder / "download.crdownload"
        temporary_file.write_text("temporary", encoding="utf-8")

        nested_folder = self.folder / "nested"
        nested_folder.mkdir()

        nested_file = nested_folder / "nested.txt"
        nested_file.write_text("nested", encoding="utf-8")

        directory = self.folder / "new_folder"
        directory.mkdir()

        self.handler.on_created(
            FileCreatedEvent(str(temporary_file))
        )

        self.handler.on_created(
            FileCreatedEvent(str(nested_file))
        )

        self.handler.on_created(
            DirCreatedEvent(str(directory))
        )

        self.assertEqual(self.detected_files, [])


class TestFolderWatcher(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_invalid_folder_and_handler_are_rejected(self):
        missing_folder = self.folder / "missing"

        with self.assertRaises(FileNotFoundError):
            FolderWatcher(missing_folder, OrganizerEventHandler(
                self.folder, lambda path: None
            ))

        file_path = self.folder / "file.txt"
        file_path.write_text("content", encoding="utf-8")

        with self.assertRaises(NotADirectoryError):
            FolderWatcher(file_path, OrganizerEventHandler(
                self.folder, lambda path: None
            ))

        with self.assertRaises(TypeError):
            FolderWatcher(self.folder, object())

    def test_watcher_detects_file_and_stops_cleanly(self):
        detected_event = Event()
        detected_files = []

        def on_file_detected(file_path):
            detected_files.append(file_path)
            detected_event.set()

        handler = OrganizerEventHandler(
            self.folder,
            on_file_detected,
        )

        watcher = FolderWatcher(self.folder, handler)

        try:
            watcher.start()

            self.assertTrue(watcher.is_running)

            with self.assertRaises(RuntimeError):
                watcher.start()

            file_path = self.folder / "detected.txt"
            file_path.write_text("content", encoding="utf-8")

            self.assertTrue(
                detected_event.wait(timeout=5),
                "Watcher did not detect the created file.",
            )

            self.assertIn(file_path.resolve(), detected_files)

        finally:
            watcher.stop()

        self.assertFalse(watcher.is_running)

        # Stop işlemi tekrar çağrıldığında hata vermemeli.
        watcher.stop()

        # Durdurulan watcher yeniden başlatılamamalı.
        with self.assertRaises(RuntimeError):
            watcher.start()


if __name__ == "__main__":
    unittest.main()
