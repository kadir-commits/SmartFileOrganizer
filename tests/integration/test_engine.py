
from pathlib import Path

from core.engine import OrganizerEngine


def test_process_lock():

    user_path = input("Test klasörünü gir: ").strip().strip('"')
    source_folder = Path(user_path).resolve()

    if not source_folder.is_dir():
        print("Geçersiz klasör.")
        return

    first_engine = OrganizerEngine(source_folder)
    second_engine = OrganizerEngine(source_folder)

    try:
        print("İlk Engine başlatılıyor...")
        first_engine.start()
        print("İlk Engine başarıyla başladı.")

        print("\nİkinci Engine başlatılmaya çalışılıyor...")

        try:
            second_engine.start()
            print("HATA: İkinci Engine de başlatıldı!")

        except RuntimeError as error:
            print("Beklenen sonuç:", error)

    finally:
        first_engine.stop()
        print("\nİlk Engine kapatıldı.")

    print("\nKilit serbest bırakıldı.")

    third_engine = OrganizerEngine(source_folder)

    try:
        third_engine.start()
        print("Üçüncü Engine başarıyla başlatıldı.")

    finally:
        third_engine.stop()
        print("Üçüncü Engine kapatıldı.")


if __name__ == "__main__":
    test_process_lock()
