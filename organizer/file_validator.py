import time
import stat
from pathlib import Path

INCOMPLETE_TEMP = {
    ".crdownload", ".part", ".partial", ".download",
    ".opdownload", ".tmp", ".temp", ".!ut"
}

SYSTEM_FILES = {"desktop.ini", "thumbs.db", ".ds_store"}


def validate(file_info: dict) -> bool:
    path = Path(file_info["path"])

    try:
        # 1 ve 2: Dosya mevcut mu ve normal bir dosya mı?
        if not path.is_file():
            return False

        # 3: Geçici uzantı mı?
        if path.suffix.lower() in INCOMPLETE_TEMP:
            return False

        # Windows dosya özellikleri
        attributes = getattr(path.stat(), "st_file_attributes", 0)

        # 4: Gizli dosya mı?
        if path.name.startswith(".") or attributes & stat.FILE_ATTRIBUTE_HIDDEN:
            return False

        # 5: Sistem dosyası mı?
        if path.name.lower() in SYSTEM_FILES or attributes & stat.FILE_ATTRIBUTE_SYSTEM:
            return False

        return True

    except OSError:
        return False

def check_file_stability(file_path: Path) -> dict | None:
    try:
        file_stats = file_path.stat()
    except OSError:
        return None

    return {
        "path": file_path,
        "size": file_stats.st_size,
        "mtime": file_stats.st_mtime_ns,
        "check_at": time.monotonic() + 5
    }

def verify_file_stability(file_info: dict) -> str:
    if time.monotonic() < file_info["check_at"]:
        return "not_due"

    path = file_info["path"]

    try:
        current_stats = path.stat()
    except OSError:
        return "missing"

    current_size = current_stats.st_size
    current_mtime = current_stats.st_mtime_ns

    if (
        current_size == file_info["size"]
        and current_mtime == file_info["mtime"]
    ):
        return "stable"

    file_info["size"] = current_size
    file_info["mtime"] = current_mtime
    file_info["check_at"] = time.monotonic() + 5

    return "changed"