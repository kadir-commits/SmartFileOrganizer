
import hashlib
import os
import shutil
import uuid

from pathlib import Path


VALID_CATEGORIES = {
    "documents",
    "images",
    "videos",
    "audio",
    "archives",
    "programs",
    "development",
    "other"
}


def create_destination(base_path: Path, files_info: list) -> dict:
    """
    Kategori veya özel hedef klasörlerini oluşturur.

    Kategori hedefleri kategori adıyla,
    özel hedefler mutlak klasör yolu ile anahtarlanır.
    """

    base_path = Path(base_path).resolve()
    destinations = {}

    for index, file_info in enumerate(files_info):

        if "destination_path" in file_info:

            destination = Path(
                file_info["destination_path"]
            ).resolve()

            destination.mkdir(
                parents=True,
                exist_ok=True
            )

            if not destination.is_dir():
                raise NotADirectoryError(destination)

            destinations[str(destination)] = destination

        else:

            if "category" not in file_info:
                raise ValueError(
                    f"{index}. elemanda category anahtarı yok."
                )

            category = file_info["category"]

            if category not in VALID_CATEGORIES:
                raise ValueError(
                    f"Geçersiz kategori: {category}"
                )

            folder = base_path / category

            folder.mkdir(
                parents=True,
                exist_ok=True
            )

            destinations[category] = folder

    return destinations


def get_unique_path(destination: Path, filename: str) -> Path:
    """Hedef klasörde kullanılmayan bir dosya yolu döndürür."""

    if not destination.is_dir():
        raise FileNotFoundError(
            f"Hedef klasör bulunamadı: {destination}"
        )

    new_path = destination / filename

    stem = Path(filename).stem
    suffix = Path(filename).suffix

    counter = 1

    while new_path.exists():
        new_path = destination / f"{stem} ({counter}){suffix}"
        counter += 1

    return new_path


def calculate_hash(path: Path) -> str:
    """Dosyanın SHA-256 özetini hesaplar."""

    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest()


def verify_source(file_info: dict, source: Path) -> None:
    """Dosyanın scanner aşamasındaki bilgilerinin değişmediğini kontrol eder."""

    current = source.stat()

    if (
        "size" in file_info
        and current.st_size != file_info["size"]
    ):
        raise OSError(
            "Dosyanın boyutu işlem öncesinde değişmiş."
        )

    if (
        "mtime" in file_info
        and current.st_mtime_ns != file_info["mtime"]
    ):
        raise OSError(
            "Dosyanın değiştirilme zamanı değişmiş."
        )


def move_file(file_info: dict, destinations: dict) -> Path:
    """
    Dosyayı kategori veya özel hedef klasörüne güvenli şekilde taşır.
    """

    source = Path(file_info["path"]).resolve()

    if not source.is_file():
        raise FileNotFoundError(
            f"Kaynak dosya bulunamadı: {source}"
        )

    if "destination_path" in file_info:

        destination_key = str(
            Path(file_info["destination_path"]).resolve()
        )

        if destination_key not in destinations:
            raise ValueError(
                "Özel hedef klasör bulunamadı."
            )

        destination = Path(
            destinations[destination_key]
        ).resolve()

    else:

        category = file_info.get("category")

        if category not in VALID_CATEGORIES:
            raise ValueError(
                f"Geçersiz kategori: {category}"
            )

        if category not in destinations:
            raise ValueError(
                f"Hedef kategori bulunamadı: {category}"
            )

        destination = Path(
            destinations[category]
        ).resolve()

    if not destination.is_dir():
        raise FileNotFoundError(
            f"Hedef klasör bulunamadı: {destination}"
        )

    if source == destination or source.parent == destination:
        raise ValueError(
            "Kaynak ve hedef klasör aynı."
        )

    if destination.is_relative_to(source):
        raise ValueError(
            "Hedef klasör kaynak dosyanın içinde olamaz."
        )

    verify_source(file_info, source)

    target = get_unique_path(
        destination,
        source.name
    )

    # Aynı disk üzerinde güvenli taşıma.
    if source.stat().st_dev == destination.stat().st_dev:

        os.link(source, target)

        try:
            source.unlink()

        except OSError:
            target.unlink(missing_ok=True)
            raise

        return target

    # Farklı disklerde geçici dosya kullanılır.
    temp_target = (
        destination / f".{uuid.uuid4().hex}.moving"
    )

    target_created = False

    try:

        verify_source(file_info, source)

        shutil.copy2(source, temp_target)

        if calculate_hash(source) != calculate_hash(temp_target):
            raise OSError(
                "Kopyalama doğrulaması başarısız."
            )

        os.link(temp_target, target)
        target_created = True

        temp_target.unlink()

        source.unlink()

        return target

    except Exception:

        temp_target.unlink(missing_ok=True)

        if target_created:
            target.unlink(missing_ok=True)

        raise
