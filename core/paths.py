from pathlib import Path


APP_DATA_DIR = (
    Path.home()
    / "AppData"
    / "Local"
    / "SmartFileOrganizer"
)

APP_DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

IPC_KEY_PATH = APP_DATA_DIR / "ipc.key"

ROLLBACK_PROTECTION_PATH = (
    APP_DATA_DIR / "rollback_protection.json"
)