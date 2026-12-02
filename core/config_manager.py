import json
from pathlib import Path


CONFIG_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "settings.json"
)

DEFAULT_CONFIG = {
    "source_folder": "C:/Users/User/Downloads",
    "auto_organize": True,
    "check_interval": 5,
        "categories": {
        "documents": True,
        "images": True,
        "videos": True,
        "audio": True,
        "archives": True,
        "programs": True,
        "development": True,
        "other": True
    },
    "startup_notice_shown": False,
    "start_with_windows": False,
    "startup_notice_acknowledged": False,
}


def ensure_config(config_path: Path = CONFIG_PATH) -> dict:
    """Ayarları okur; dosya yoksa önce varsayılan ayarlarla oluşturur."""

    if not config_path.is_file():
        config_path.parent.mkdir(parents=True, exist_ok=True)

        # "x" modu mevcut bir dosyanın üzerine yazmaz.
        with config_path.open("x", encoding="utf-8") as file:
            json.dump(DEFAULT_CONFIG, file, indent=4, ensure_ascii=False)

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    updated = False

    for key, value in DEFAULT_CONFIG.items():
        if key not in config:
            config[key] = value
            updated = True

    if updated:
        save_config(config, config_path)

    return config




def save_config(config: dict, config_path: Path = CONFIG_PATH) -> None:
    """Verilen ayarları JSON dosyasına kaydeder."""

    config_path.parent.mkdir(parents=True, exist_ok=True)

    with config_path.open("w", encoding="utf-8") as file:
        json.dump(config, file, indent=4, ensure_ascii=False)



def validate_config(config: dict) -> bool:
    """Ayarlar geçerliyse True, değilse False döndürür."""

    # En dıştaki veri sözlük değilse anahtarlar kontrol edilemez.
    if type(config) is not dict:
        return False

    # get(), anahtar yoksa None döndürür ve tür kontrolü başarısız olur.
    if type(config.get("source_folder")) is not str:
        return False

    if type(config.get("auto_organize")) is not bool:
        return False

    interval = config.get("check_interval")

    # type() kontrolü True ve False değerlerini int saymaz.
    if type(interval) is not int or interval <= 0:
        return False

    categories = config.get("categories")

    if type(categories) is not dict:
        return False

    if type(config.get("startup_notice_shown")) is not bool:
        return False

    if type(config.get("startup_notice_acknowledged")) is not bool:
        return False

    if type(config.get("start_with_windows")) is not bool:
        return False
    return all(type(value) is bool for value in categories.values())



def load_config(config_path: Path = CONFIG_PATH) -> dict:
    """Ayarları okur, doğrular ve döndürür."""

    config = ensure_config(config_path)

    if not validate_config(config):
        raise ValueError(f"Geçersiz ayar dosyası: {config_path}")

    return config