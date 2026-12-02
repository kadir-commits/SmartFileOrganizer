from pathlib import Path

# Scans a given folder and collects information about its files.
def scan(user_path:Path)->list:

    files_info = []

    if not user_path.exists():
        raise ValueError ("Given user path does not exist")

    if user_path.is_file():
        raise ValueError ("Given user path not be a file")

    for file in user_path.iterdir():
        if file.is_file():
            files_info.append(
                {
                    "name": file.name,
                    "extension": file.suffix,
                    "size": file.stat().st_size,
                    "path": file.resolve()
                }
            )
    return files_info