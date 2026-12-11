
from core.history_manager import (
    append_history_record,
    history_file_lock
)

import json
import hashlib
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone

from core.rollback_protection import add_protected_file


# --------------------------------------------------
# HASH
# --------------------------------------------------

def calculate_hash(path: Path) -> str:
    sha256 = hashlib.sha256()

    with Path(path).open("rb") as file:
        while chunk := file.read(1024 * 1024):
            sha256.update(chunk)

    return sha256.hexdigest()


# --------------------------------------------------
# HISTORY
# --------------------------------------------------

def load_history(history_path: Path) -> list:
    history_path = Path(history_path)

    if not history_path.is_file():
        raise FileNotFoundError(
            f"History dosyası bulunamadı: {history_path}"
        )

    records = []

    with history_file_lock(history_path):
        with history_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            for line_number, line in enumerate(file, start=1):
                if not line.strip():
                    continue

                try:
                    records.append(json.loads(line))

                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"History dosyasında bozuk kayıt: {line_number}"
                    ) from error

    return records


def save_history(record: dict, history_path: Path) -> None:
    record = record.copy()

    record.setdefault(
        "timestamp",
        datetime.now(timezone.utc).isoformat()
    )

    append_history_record(
        record,
        history_path
    )


# --------------------------------------------------
# PATH VALIDATION
# --------------------------------------------------

def is_inside_folder(path: Path, folder: Path) -> bool:
    path = Path(path).resolve()
    folder = Path(folder).resolve()

    try:
        path.relative_to(folder)
        return path != folder

    except ValueError:
        return False


def get_record_key(record: dict) -> str:
    return str(
        Path(record["destination_path"]).resolve()
    ).casefold()


# --------------------------------------------------
# ROLLBACK FILE
# --------------------------------------------------

def restore_file(
    record: dict,
    root_folder: Path,
    history_path: Path,
    rollback_started_record: dict | None = None
) -> None:

    root_folder = Path(root_folder).resolve()

    source = Path(record["source_path"]).resolve()
    destination = Path(record["destination_path"]).resolve()

    expected_hash = record.get("sha256")

    if not expected_hash:
        raise ValueError(
            "Dosyanın SHA-256 kaydı bulunamadı."
        )

    if source.parent != root_folder:
        raise ValueError("Geçersiz kaynak dosya yolu.")

    if not is_inside_folder(destination, root_folder):
        raise ValueError("Geçersiz hedef dosya yolu.")

    if destination.parent == root_folder:
        raise ValueError("Hedef bir kategori klasörü değil.")

    temporary_path = None

    if rollback_started_record:
        temporary_value = rollback_started_record.get(
            "temporary_path"
        )

        if temporary_value:
            temporary_path = Path(temporary_value).resolve()

            if temporary_path.parent != root_folder:
                raise ValueError("Geçersiz geçici dosya yolu.")

    # --------------------------------------------------
    # PREVIOUS ROLLBACK RECOVERY
    # --------------------------------------------------

    if source.exists():

        if rollback_started_record is None:
            raise FileExistsError(
                f"Kaynak konumda zaten dosya var: {source}"
            )

        if temporary_path is None or not temporary_path.is_file():
            raise RuntimeError(
                "Önceki rollback işlemi doğrulanamıyor."
            )

        if not os.path.samefile(source, temporary_path):
            raise RuntimeError(
                "Kaynak dosyanın rollback işlemine ait olduğu doğrulanamadı."
            )

        if calculate_hash(source) != expected_hash:
            raise ValueError(
                "Geri alınan dosyanın hash değeri uyuşmuyor."
            )

        add_protected_file(
            source,
            expected_hash,
            record["operation_id"]
        )

        if destination.exists():

            if calculate_hash(destination) != expected_hash:
                raise ValueError(
                    "Hedef dosyanın içeriği değişmiş. Silme işlemi reddedildi."
                )

            destination.unlink()

        save_history(
            {
                "operation_id": record["operation_id"],
                "event": "file_move_rolled_back",
                "source_path": str(source),
                "destination_path": str(destination),
                "sha256": expected_hash
            },
            history_path
        )

        if temporary_path.exists():
            temporary_path.unlink()

        return

    # --------------------------------------------------
    # ORIGINAL DESTINATION VALIDATION
    # --------------------------------------------------

    if not destination.is_file():
        raise FileNotFoundError(
            f"Geri alınacak dosya bulunamadı: {destination}"
        )

    if calculate_hash(destination) != expected_hash:
        raise ValueError(
            "Dosyanın içeriği taşındıktan sonra değişmiş. "
            "Rollback reddedildi."
        )

    # --------------------------------------------------
    # PREPARE TEMPORARY COPY
    # --------------------------------------------------

    temporary_is_valid = (
        temporary_path is not None
        and temporary_path.is_file()
        and calculate_hash(temporary_path) == expected_hash
    )

    if temporary_is_valid:
        pass

    else:
        if temporary_path is not None and temporary_path.exists():

            if not temporary_path.is_file():
                raise RuntimeError(
                    "Geçici dosya yolu bir dosyaya ait değil."
                )

            temporary_path.unlink()

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".rollback_",
            suffix=".tmp",
            dir=root_folder
        )

        temporary_path = Path(temporary_name)

        try:
            with os.fdopen(descriptor, "wb") as temporary_file:
                with destination.open("rb") as original_file:

                    while chunk := original_file.read(1024 * 1024):
                        temporary_file.write(chunk)

                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            destination_stat = destination.stat()

            os.utime(
                temporary_path,
                ns=(
                    destination_stat.st_atime_ns,
                    destination_stat.st_mtime_ns
                )
            )

            if calculate_hash(temporary_path) != expected_hash:
                raise ValueError(
                    "Geçici dosyanın hash doğrulaması başarısız."
                )

        except Exception:
            if temporary_path.exists():
                temporary_path.unlink()

            raise

        save_history(
            {
                "operation_id": record["operation_id"],
                "event": "file_move_rollback_started",
                "source_path": str(source),
                "destination_path": str(destination),
                "temporary_path": str(temporary_path),
                "sha256": expected_hash
            },
            history_path
        )

    # --------------------------------------------------
    # RESTORE WITHOUT OVERWRITING
    # --------------------------------------------------

    os.link(temporary_path, source)

    if calculate_hash(source) != expected_hash:
        raise ValueError(
            "Geri yüklenen dosyanın hash doğrulaması başarısız."
        )

    add_protected_file(
        source,
        expected_hash,
        record["operation_id"]
    )

    # --------------------------------------------------
    # REMOVE ORIGINAL DESTINATION
    # --------------------------------------------------

    destination.unlink()

    # --------------------------------------------------
    # COMPLETE ROLLBACK
    # --------------------------------------------------

    save_history(
        {
            "operation_id": record["operation_id"],
            "event": "file_move_rolled_back",
            "source_path": str(source),
            "destination_path": str(destination),
            "sha256": expected_hash
        },
        history_path
    )

    if temporary_path.exists():
        temporary_path.unlink()


# --------------------------------------------------
# EMPTY DIRECTORY CLEANUP
# --------------------------------------------------

def remove_empty_directories(
    records: list,
    operation_id: str,
    root_folder: Path,
    history_path: Path
) -> list:

    root_folder = Path(root_folder).resolve()

    removed_directories = []

    already_removed = {
        str(Path(record["path"]).resolve()).casefold()
        for record in records
        if (
            record.get("event") == "directory_removed"
            and record.get("operation_id") == operation_id
        )
    }

    created_directories = [
        record
        for record in records
        if (
            record.get("event") == "directory_created"
            and record.get("operation_id") == operation_id
        )
    ]

    for record in reversed(created_directories):

        directory = Path(record["path"]).resolve()

        if directory.parent != root_folder:
            continue

        if str(directory).casefold() in already_removed:
            continue

        if not directory.is_dir():
            continue

        try:
            directory.rmdir()

            save_history(
                {
                    "operation_id": operation_id,
                    "event": "directory_removed",
                    "path": str(directory)
                },
                history_path
            )

            removed_directories.append(str(directory))

        except OSError:
            continue

    return removed_directories


# --------------------------------------------------
# ROLLBACK OPERATION
# --------------------------------------------------

def rollback_operation(
    operation_id: str,
    history_path: Path
) -> dict:

    history = load_history(history_path)

    operation_records = [
        record
        for record in history
        if record.get("operation_id") == operation_id
    ]

    if not operation_records:
        raise ValueError(
            f"Operation bulunamadı: {operation_id}"
        )

    operation_started = next(
        (
            record
            for record in operation_records
            if record.get("event") == "operation_started"
        ),
        None
    )

    operation_finished = next(
        (
            record
            for record in reversed(operation_records)
            if record.get("event") == "operation_finished"
        ),
        None
    )

    if operation_finished is None:
        raise RuntimeError(
            "Operation henüz tamamlanmamış."
        )

    if operation_finished.get("status") not in (
        "completed",
        "completed_with_errors"
    ):
        raise RuntimeError(
            "Bu operation rollback için uygun değil."
        )

    if operation_started is None:
        raise ValueError(
            "Operation başlangıç kaydı bulunamadı."
        )

    root_folder = Path(
        operation_started["source_folder"]
    ).resolve()

    completed_moves = [
        record
        for record in operation_records
        if record.get("event") == "file_move_completed"
    ]

    already_rolled_back = {
        get_record_key(record)
        for record in operation_records
        if record.get("event") == "file_move_rolled_back"
    }

    rollback_started = {}

    for record in operation_records:
        if record.get("event") == "file_move_rollback_started":
            rollback_started[get_record_key(record)] = record

    successful = []
    failed = []

    for record in reversed(completed_moves):

        key = get_record_key(record)

        if key in already_rolled_back:
            continue

        try:
            restore_file(
                record,
                root_folder,
                history_path,
                rollback_started.get(key)
            )

            successful.append(record["source_path"])

        except Exception as error:
            failed.append(
                {
                    "source_path": record.get("source_path"),
                    "destination_path": record.get("destination_path"),
                    "error": str(error)
                }
            )

    updated_history = load_history(history_path)

    removed_directories = remove_empty_directories(
        updated_history,
        operation_id,
        root_folder,
        history_path
    )

    return {
        "successful": successful,
        "failed": failed,
        "removed_directories": removed_directories
    }