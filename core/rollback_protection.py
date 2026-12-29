
import json
import os
import threading

from pathlib import Path

from core.paths import ROLLBACK_PROTECTION_PATH


# --------------------------------------------------
# THREAD LOCK
# --------------------------------------------------

_PROTECTION_LOCK = threading.RLock()


# --------------------------------------------------
# PATH NORMALIZATION
# --------------------------------------------------


def normalize_path(path: str | Path) -> str:
    """Normalize a file path for comparison."""

    if isinstance(path, Path):
        path = str(path)

    if not isinstance(path, str) or not path.strip():
        raise ValueError("Invalid file path.")

    return str(
        Path(path).expanduser().resolve()
    ).casefold()



# --------------------------------------------------
# INITIALIZATION
# --------------------------------------------------

def initialize_protection_file():
    """Create the protection file if it does not exist."""

    with _PROTECTION_LOCK:

        if not ROLLBACK_PROTECTION_PATH.exists():
            ROLLBACK_PROTECTION_PATH.write_text(
                json.dumps(
                    {"protected_files": []},
                    indent=4
                ),
                encoding="utf-8"
            )


# --------------------------------------------------
# LOAD RECORDS
# --------------------------------------------------

def load_protection_records():
    """Load protected file records."""

    with _PROTECTION_LOCK:

        initialize_protection_file()

        try:
            with ROLLBACK_PROTECTION_PATH.open(
                "r",
                encoding="utf-8"
            ) as file:
                data = json.load(file)

        except (json.JSONDecodeError, OSError) as error:
            raise ValueError(
                "Rollback protection file could not be read."
            ) from error

        if (
            not isinstance(data, dict)
            or not isinstance(data.get("protected_files"), list)
        ):
            raise ValueError(
                "Invalid rollback protection data."
            )

        records = data["protected_files"]

        for record in records:

            if (
                not isinstance(record, dict)
                or not isinstance(record.get("path"), str)
                or not isinstance(record.get("sha256"), str)
                or not isinstance(record.get("operation_id"), str)
            ):
                raise ValueError(
                    "Invalid rollback protection record."
                )

        return records


# --------------------------------------------------
# SAVE RECORDS
# --------------------------------------------------

def save_protection_records(records):
    """Save protected file records atomically."""

    if not isinstance(records, list):
        raise ValueError("Records must be a list.")

    with _PROTECTION_LOCK:

        initialize_protection_file()

        temp_path = ROLLBACK_PROTECTION_PATH.with_suffix(
            ".tmp"
        )

        try:
            with temp_path.open(
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    {"protected_files": records},
                    file,
                    indent=4,
                    ensure_ascii=False
                )

                file.flush()
                os.fsync(file.fileno())

            temp_path.replace(
                ROLLBACK_PROTECTION_PATH
            )

        except OSError:

            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass

            raise


# --------------------------------------------------
# ADD PROTECTED FILE
# --------------------------------------------------

def add_protected_file(path, sha256, operation_id):
    """Add a file to rollback protection."""

    if not isinstance(sha256, str) or not sha256.strip():
        raise ValueError("Invalid SHA-256 hash.")

    if not isinstance(operation_id, str) or not operation_id.strip():
        raise ValueError("Invalid operation ID.")

    normalized_path = normalize_path(path)

    with _PROTECTION_LOCK:

        records = load_protection_records()

        filtered_records = [
            record
            for record in records
            if normalize_path(record["path"]) != normalized_path
        ]

        filtered_records.append({
            "path": str(Path(path).expanduser().resolve()),
            "sha256": sha256.lower(),
            "operation_id": operation_id
        })

        save_protection_records(filtered_records)


# --------------------------------------------------
# CHECK PROTECTION
# --------------------------------------------------


def is_file_protected(path, sha256):
    """Check whether a file is protected by rollback."""

    normalized_path = normalize_path(path)

    if not isinstance(sha256, str) or not sha256.strip():
        raise ValueError("Invalid SHA-256 hash.")

    with _PROTECTION_LOCK:

        records = load_protection_records()

        for record in records:

            record_path = normalize_path(
                record["path"]
            )

            if record_path != normalized_path:
                continue

            # File no longer exists.
            # Remove its outdated protection record.
            if not Path(record["path"]).is_file():

                filtered_records = [
                    item
                    for item in records
                    if normalize_path(item["path"]) != normalized_path
                ]

                save_protection_records(filtered_records)

                return False

            if record["sha256"].lower() == sha256.lower():
                return True

            # File content changed.
            # Remove its outdated protection record.

            filtered_records = [
                item
                for item in records
                if normalize_path(item["path"]) != normalized_path
            ]

            save_protection_records(filtered_records)

            return False

        return False



# --------------------------------------------------
# REMOVE PROTECTED FILE
# --------------------------------------------------

def remove_protected_file(path):
    """Remove a file from rollback protection."""

    normalized_path = normalize_path(path)

    with _PROTECTION_LOCK:

        records = load_protection_records()

        filtered_records = [
            record
            for record in records
            if normalize_path(record["path"]) != normalized_path
        ]

        save_protection_records(filtered_records)
