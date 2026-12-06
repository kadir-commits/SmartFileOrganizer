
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
