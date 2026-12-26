import json
import uuid
import os
import threading

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


# --------------------------------------------------
# THREAD LOCK
# --------------------------------------------------

_HISTORY_THREAD_LOCK = threading.Lock()


# --------------------------------------------------
# TIMESTAMP
# --------------------------------------------------

def get_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------
# PROCESS LOCK
# --------------------------------------------------

@contextmanager
def history_file_lock(history_path: Path):

    history_path = Path(history_path).resolve()

    history_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    lock_path = history_path.with_name(
        history_path.name + ".lock"
    )

    with _HISTORY_THREAD_LOCK:

        with lock_path.open("a+b") as lock_file:

            # Kilit dosyasının en az bir byte içermesini sağla.
            lock_file.seek(0, os.SEEK_END)

            if lock_file.tell() == 0:
                lock_file.write(b"\0")
                lock_file.flush()

            lock_file.seek(0)

            if os.name == "nt":

                import msvcrt

                msvcrt.locking(
                    lock_file.fileno(),
                    msvcrt.LK_LOCK,
                    1
                )

                try:
                    yield

                finally:
                    lock_file.seek(0)

                    msvcrt.locking(
                        lock_file.fileno(),
                        msvcrt.LK_UNLCK,
                        1
                    )

            else:

                import fcntl

                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_EX
                )

                try:
                    yield

                finally:
                    fcntl.flock(
                        lock_file.fileno(),
                        fcntl.LOCK_UN
                    )


# --------------------------------------------------
# CENTRAL HISTORY WRITER
# --------------------------------------------------

def append_history_record(
    record: dict,
    history_path: Path
) -> None:

    history_path = Path(history_path).resolve()

    history_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    serialized_record = (
        json.dumps(record, ensure_ascii=False) + "\n"
    )

    with history_file_lock(history_path):

        with history_path.open(
            "a",
            encoding="utf-8",
            newline="\n"
        ) as file:

            file.write(serialized_record)

            file.flush()
            os.fsync(file.fileno())


# --------------------------------------------------
# EVENT RECORDING
# --------------------------------------------------

def record_event(
    operation_id: str,
    event: str,
    history_path: Path,
    **details
) -> None:

    record = {
        "operation_id": operation_id,
        "event": event,
        "timestamp": get_timestamp(),
        **details
    }

    append_history_record(
        record,
        history_path
    )


# --------------------------------------------------
# OPERATION CREATION
# --------------------------------------------------

def create_operation(
    source_folder: Path,
    history_path: Path
) -> dict:

    operation = {
        "operation_id": str(uuid.uuid4()),
        "source_folder": str(
            Path(source_folder).resolve()
        ),
        "timestamp": get_timestamp(),
        "status": "in_progress"
    }

    record_event(
        operation["operation_id"],
        "operation_started",
        history_path,
        source_folder=operation["source_folder"],
        status="in_progress"
    )

    return operation


def read_history_records(
    history_path: Path,
    limit: int = 100,
    source_folder: str | None = None
) -> list[dict]:

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    history_path = Path(history_path).resolve()

    if not history_path.exists():
        return []

    records = []

    with history_file_lock(history_path):

        with history_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                line = line.strip()

                if not line:
                    continue

                try:
                    record = json.loads(line)

                except json.JSONDecodeError:
                    continue

                if isinstance(record, dict):
                    records.append(record)

    if source_folder is not None:

        target_folder = str(
            Path(source_folder).expanduser().resolve()
        ).casefold()

        operation_folders = {}

        for record in records:

            if record.get("event") != "operation_started":
                continue

            operation_id = record.get("operation_id")
            folder = record.get("source_folder")

            if operation_id and folder:
                operation_folders[operation_id] = str(
                    Path(folder).expanduser().resolve()
                ).casefold()

        records = [
            record
            for record in records
            if operation_folders.get(
                record.get("operation_id")
            ) == target_folder
        ]

    records.sort(
        key=lambda record: record.get("timestamp", ""),
        reverse=True
    )

    return records[:limit]


def load_all_history_records(history_path: Path) -> list[dict]:

    history_path = Path(history_path).resolve()

    if not history_path.exists():
        return []

    records = []

    with history_file_lock(history_path):

        with history_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                line = line.strip()

                if not line:
                    continue

                try:
                    record = json.loads(line)

                except json.JSONDecodeError:
                    continue

                if isinstance(record, dict):
                    records.append(record)

    return records


def read_operations(
    history_path: Path,
    limit: int = 100,
    source_folder: str | None = None
) -> list[dict]:

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    records = load_all_history_records(history_path)

    operations = {}
    normalized_source_paths = {}

    # --------------------------------------------------
    # GROUP RECORDS
    # --------------------------------------------------

    for record in records:

        operation_id = record.get("operation_id")

        if not operation_id:
            continue

        if operation_id not in operations:
            operations[operation_id] = {
                "operation_id": operation_id,
                "source_folder": None,
                "timestamp": None,
                "status": "in_progress",
                "files": [],
                "successful_count": 0,
                "failed_count": 0,
                "skipped_count": 0,
                "rolled_back_count": 0,
                "rollback_available": False,
                "_file_map": {}
            }

        operation = operations[operation_id]
        event = record.get("event")

        # --------------------------------------------------
        # OPERATION STARTED
        # --------------------------------------------------

        if event == "operation_started":

            operation["source_folder"] = record.get("source_folder")
            operation["timestamp"] = record.get("timestamp")

        # --------------------------------------------------
        # OPERATION FINISHED
        # --------------------------------------------------

        elif event == "operation_finished":

            operation["status"] = record.get(
                "status",
                "unknown"
            )

        # --------------------------------------------------
        # FILE EVENTS
        # --------------------------------------------------

        elif event in {
            "file_move_completed",
            "file_move_failed",
            "file_move_skipped",
            "file_move_protected",
            "file_move_rolled_back"
        }:

            source_path = record.get("source_path")

            if not source_path:
                continue

            # Aynı dosya yolunu tekrar tekrar çözümlemeyi önle.
            file_key = normalized_source_paths.get(source_path)

            if file_key is None:
                file_key = str(
                    Path(source_path).resolve()
                ).casefold()

                normalized_source_paths[source_path] = file_key

            file_info = operation["_file_map"].get(file_key)

            if file_info is None:

                file_info = {
                    "source_path": source_path,
                    "destination_path": record.get("destination_path"),
                    "category": record.get("category"),
                    "sha256": record.get("sha256"),
                    "status": None,
                    "error": None,
                    "reason": None
                }

                operation["_file_map"][file_key] = file_info

            if event == "file_move_completed":

                file_info.update({
                    "destination_path": record.get("destination_path"),
                    "category": record.get("category"),
                    "sha256": record.get("sha256"),
                    "status": "moved"
                })

            elif event == "file_move_failed":

                file_info.update({
                    "status": "failed",
                    "error": record.get("error")
                })

            elif event == "file_move_skipped":

                file_info.update({
                    "status": "skipped",
                    "reason": record.get("reason")
                })

            elif event == "file_move_protected":

                file_info.update({
                    "status": "protected",
                    "reason": record.get("reason")
                })

            elif event == "file_move_rolled_back":

                file_info["status"] = "rolled_back"

    # --------------------------------------------------
    # BUILD OPERATION SUMMARIES
    # --------------------------------------------------

    result = []

    # Seçilen klasörü yalnızca bir kez çözümle.
    target_folder = None
    normalized_folders = {}

    if source_folder is not None:
        target_folder = str(
            Path(source_folder).expanduser().resolve()
        ).casefold()

    for operation in operations.values():

        operation["files"] = list(
            operation.pop("_file_map").values()
        )

        files = operation["files"]

        operation["successful_count"] = sum(
            file["status"] in {"moved", "rolled_back"}
            for file in files
        )

        operation["failed_count"] = sum(
            file["status"] == "failed"
            for file in files
        )

        operation["skipped_count"] = sum(
            file["status"] in {"skipped", "protected"}
            for file in files
        )

        operation["protected_count"] = sum(
            file["status"] == "protected"
            for file in files
        )

        operation["rolled_back_count"] = sum(
            file["status"] == "rolled_back"
            for file in files
        )

        operation["remaining_count"] = (
            operation["successful_count"]
            - operation["rolled_back_count"]
        )

        # Geri alma durumunu operasyon durumundan ayır.
        if operation["rolled_back_count"] == 0:
            operation["rollback_status"] = "not_started"

        elif operation["remaining_count"] == 0:
            operation["rollback_status"] = "rolled_back"

        else:
            operation["rollback_status"] = "partially_rolled_back"

        operation["rollback_available"] = (
            operation["status"] in {
                "completed",
                "completed_with_errors"
            }
            and operation["remaining_count"] > 0
        )

        # Kaynak klasör filtresi.
        if source_folder is not None:

            operation_folder = operation["source_folder"]

            if not operation_folder:
                continue

            normalized_folder = normalized_folders.get(operation_folder)

            if normalized_folder is None:
                normalized_folder = str(
                    Path(operation_folder).expanduser().resolve()
                ).casefold()

                normalized_folders[operation_folder] = normalized_folder

            if normalized_folder != target_folder:
                continue

        result.append(operation)

    result.sort(
        key=lambda operation: operation["timestamp"] or "",
        reverse=True
    )

    return result[:limit]