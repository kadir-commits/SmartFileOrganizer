
import json
import hashlib
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone

from core.history_manager import (
    append_history_record,
    history_file_lock,
    get_history_path_for_operation
)

from core.rollback_protection import (
    add_protected_file,
    is_file_protected
)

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

def load_history(
    history_path: Path,
    operation_id: str | None = None
) -> list:
    history_path = Path(history_path)

    if operation_id is not None:
        history_path = get_history_path_for_operation(
            operation_id,
            history_path
        )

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
    record.setdefault("timestamp", datetime.now(timezone.utc).isoformat())

    operation_id = record.get("operation_id")
    if not operation_id:
        raise ValueError("History kaydı operation_id içermelidir.")

    target_history_path = get_history_path_for_operation(
        operation_id,
        history_path
    )

    append_history_record(record, target_history_path)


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




def cleanup_rollback_temporary_file(
    completed_record: dict,
    rollback_started_record: dict,
    root_folder: Path
) -> None:

    root_folder = Path(root_folder).resolve()

    restored_value = (
        rollback_started_record.get("restored_path")
        or completed_record["source_path"]
    )

    restored_path = Path(restored_value)

    temporary_path = Path(
        rollback_started_record["temporary_path"]
    )

    # Sembolik bağlantıları kabul etme.
    if restored_path.is_symlink() or temporary_path.is_symlink():
        raise RuntimeError(
            "Rollback cleanup does not allow symbolic links."
        )

    restored_path = restored_path.resolve()

    # Geri yüklenen dosya doğrudan kaynak klasöründe olmalı.
    if restored_path.parent != root_folder:
        raise ValueError(
            "Rollback restored path is outside the source folder."
        )

    # Geçici dosya da doğrudan kaynak klasöründe olmalı.
    if temporary_path.parent.resolve() != root_folder:
        raise ValueError(
            "Rollback temporary file is outside the source folder."
        )

    if not (
        temporary_path.name.startswith(".rollback_")
        and temporary_path.name.endswith(".tmp")
    ):
        raise ValueError(
            "Invalid rollback temporary file name."
        )

    # Geçici dosya zaten temizlenmiş olabilir.
    if not temporary_path.exists():
        return

    if not temporary_path.is_file():
        raise RuntimeError(
            "Rollback temporary path is not a regular file."
        )

    if not restored_path.is_file():
        raise FileNotFoundError(
            "Restored file was not found."
        )

    # İki yol aynı dosya nesnesini göstermeli.
    if not os.path.samefile(restored_path, temporary_path):
        raise ValueError(
            "Temporary file does not match the restored file."
        )

    expected_hash = completed_record.get("sha256")
    rollback_hash = rollback_started_record.get("sha256")

    if not expected_hash or expected_hash != rollback_hash:
        raise ValueError(
            "Rollback history hash records do not match."
        )

    if calculate_hash(temporary_path) != expected_hash:
        raise ValueError(
            "Temporary file hash verification failed."
        )

    temporary_path.unlink()



# --------------------------------------------------
# ROLLBACK FILE
# --------------------------------------------------

def get_unique_restore_path(source: Path) -> Path:
    """
    Kaynak klasöründe çakışmayan bir geri yükleme yolu bulur.
    """
    if not source.exists() and not source.is_symlink():
        return source

    counter = 1

    while True:
        candidate = source.with_name(
            f"{source.stem} ({counter}){source.suffix}"
        )

        if not candidate.exists() and not candidate.is_symlink():
            return candidate

        counter += 1

def restore_file(
    record: dict,
    root_folder: Path,
    history_path: Path,
    rollback_started_record: dict | None = None
) -> Path:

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

    restored_path = None

    if rollback_started_record:
        restored_value = rollback_started_record.get(
            "restored_path"
        )

        if restored_value:
            restored_path = Path(restored_value)

            if restored_path.is_symlink():
                raise ValueError(
                    "Geçersiz geri yükleme yolu."
                )

            restored_path = restored_path.resolve()

            if restored_path.parent != root_folder:
                raise ValueError(
                    "Geri yükleme yolu kaynak klasörünün dışında."
                )

    # --------------------------------------------------
    # PREVIOUS ROLLBACK RECOVERY
    # --------------------------------------------------

    if rollback_started_record is not None:

        recovery_path = restored_path or source

        if recovery_path.exists():

            if temporary_path is None or not temporary_path.is_file():
                raise RuntimeError(
                    "Önceki rollback işlemi doğrulanamıyor."
                )

            if not os.path.samefile(recovery_path, temporary_path):
                raise RuntimeError(
                    "Geri yüklenen dosyanın rollback işlemine ait olduğu doğrulanamadı."
                )

            if calculate_hash(recovery_path) != expected_hash:
                raise ValueError(
                    "Geri alınan dosyanın hash değeri uyuşmuyor."
                )

            add_protected_file(
                recovery_path,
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
                    "restored_path": str(recovery_path),
                    "destination_path": str(destination),
                    "sha256": expected_hash
                },
                history_path
            )

            if temporary_path.exists():
                temporary_path.unlink()

            return recovery_path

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
    # SELECT RESTORE PATH
    # --------------------------------------------------

    if restored_path is None:

        if not source.exists() and not source.is_symlink():
            restored_path = source

        else:
            source_is_protected = False

            if source.is_file() and not source.is_symlink():
                source_hash = calculate_hash(source)

                source_is_protected = is_file_protected(
                    source,
                    source_hash
                )

            if source_is_protected:
                restored_path = get_unique_restore_path(source)

            else:
                raise FileExistsError(
                    f"Kaynak konumda zaten dosya var: {source}"
                )

    # --------------------------------------------------
    # PREPARE TEMPORARY COPY
    # --------------------------------------------------

    temporary_created = False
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
        temporary_created = True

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

    try:
        save_history(
            {
                "operation_id": record["operation_id"],
                "event": "file_move_rollback_started",
                "source_path": str(source),
                "restored_path": str(restored_path),
                "destination_path": str(destination),
                "temporary_path": str(temporary_path),
                "sha256": expected_hash
            },
            history_path
        )

    except Exception as error:

        if temporary_created and temporary_path.exists():
            try:
                temporary_path.unlink()
            except OSError as cleanup_error:
                error.add_note(
                    f"Temporary file cleanup failed: {cleanup_error}"
                )

        raise

    # --------------------------------------------------
    # RESTORE WITHOUT OVERWRITING
    # --------------------------------------------------

    os.link(temporary_path, restored_path)

    if calculate_hash(restored_path) != expected_hash:
        raise ValueError(
            "Geri yüklenen dosyanın hash doğrulaması başarısız."
        )

    add_protected_file(
        restored_path,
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
            "restored_path": str(restored_path),
            "destination_path": str(destination),
            "sha256": expected_hash
        },
        history_path
    )

    if temporary_path.exists():
        temporary_path.unlink()

    return restored_path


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

    history = load_history(history_path, operation_id)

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
    cleanup_failed = []

    for record in reversed(completed_moves):

        key = get_record_key(record)

        if key in already_rolled_back:

            rollback_record = rollback_started.get(key)

            if rollback_record is not None:
                try:
                    cleanup_rollback_temporary_file(
                        record,
                        rollback_record,
                        root_folder
                    )

                except Exception as error:
                    cleanup_failed.append(
                        {
                            "source_path": record.get("source_path"),
                            "destination_path": record.get("destination_path"),
                            "error": str(error)
                        }
                    )

            continue

        try:
            restored_path = restore_file(
                record,
                root_folder,
                history_path,
                rollback_started.get(key)
            )

            successful.append(str(restored_path))

        except Exception as error:
            failed.append(
                {
                    "source_path": record.get("source_path"),
                    "destination_path": record.get("destination_path"),
                    "error": str(error)
                }
            )

    updated_history = load_history(history_path, operation_id)

    removed_directories = remove_empty_directories(
        updated_history,
        operation_id,
        root_folder,
        history_path
    )

    return {
        "successful": successful,
        "failed": failed,
        "cleanup_failed": cleanup_failed,
        "removed_directories": removed_directories
    }
