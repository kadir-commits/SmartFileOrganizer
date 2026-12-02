
import logging
from pathlib import Path
from threading import Lock

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


logger = logging.getLogger(__name__)


class FolderWatcher:

    def __init__(
        self,
        folder_path: Path,
        event_handler: FileSystemEventHandler
    ):
        self.folder_path = Path(folder_path).resolve()

        if not self.folder_path.exists():
            raise FileNotFoundError(self.folder_path)

        if not self.folder_path.is_dir():
            raise NotADirectoryError(self.folder_path)

        if not isinstance(event_handler, FileSystemEventHandler):
            raise TypeError("Invalid event handler.")

        self.event_handler = event_handler
        self.observer = Observer()

        self._lock = Lock()
        self._started = False
        self._stopped = False

    def start(self) -> None:

        with self._lock:

            if self._started:
                raise RuntimeError(
                    "FolderWatcher is already running."
                )

            if self._stopped:
                raise RuntimeError(
                    "Stopped FolderWatcher cannot be restarted."
                )

            self.observer.schedule(
                self.event_handler,
                str(self.folder_path),
                recursive=False
            )

            try:
                self.observer.start()
                self._started = True

                logger.info(
                    "FolderWatcher started: %s",
                    self.folder_path
                )

            except Exception:
                self.observer.stop()
                self._stopped = True
                raise

    def stop(self) -> None:

        with self._lock:

            if self._stopped:
                return

            self._stopped = True
            started = self._started

        if started:
            self.observer.stop()
            self.observer.join()

        logger.info(
            "FolderWatcher stopped: %s",
            self.folder_path
        )

    @property
    def is_running(self) -> bool:
        return self.observer.is_alive()
