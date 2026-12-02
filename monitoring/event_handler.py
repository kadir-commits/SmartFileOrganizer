
import logging
from pathlib import Path
from collections.abc import Callable

from watchdog.events import FileSystemEventHandler


logger = logging.getLogger(__name__)

TEMPORARY_EXTENSIONS = {
    ".crdownload",
    ".part",
    ".tmp",
    ".temp",
    ".download",
}


class OrganizerEventHandler(FileSystemEventHandler):

    def __init__(
        self,
        watched_folder: Path,
        on_file_detected: Callable[[Path], None]
    ):
        super().__init__()

        self.watched_folder = Path(watched_folder).resolve()
        self.on_file_detected = on_file_detected

    def on_created(self, event):
        if event.is_directory:
            return

        self._handle_file(Path(event.src_path))

    def on_moved(self, event):
        if event.is_directory:
            return

        # Dosyanın yeni konumunu dikkate alıyoruz.
        self._handle_file(Path(event.dest_path))

    def _handle_file(self, file_path: Path) -> None:
        try:
            if file_path.suffix.lower() in TEMPORARY_EXTENSIONS:
                return

            if file_path.is_symlink():
                return

            if not file_path.is_file():
                return

            resolved_path = file_path.resolve()

            # Yalnızca izlenen klasörün doğrudan
            # içerisindeki dosyaları kabul ediyoruz.
            if resolved_path.parent != self.watched_folder:
                return

            logger.info("Yeni dosya algılandı: %s", resolved_path)

            self.on_file_detected(resolved_path)

        except OSError:
            logger.exception(
                "Dosya olayı işlenirken dosya sistemi hatası oluştu."
            )

        except Exception:
            logger.exception(
                "Dosya olayı callback işlemi başarısız oldu."
            )
