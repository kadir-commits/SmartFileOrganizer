
import time
from pathlib import Path
from threading import Event, Lock

from monitoring.folder_watcher import FolderWatcher
from monitoring.event_handler import OrganizerEventHandler


def main():

    folder_path = input(
        "Test klasörünün yolunu gir: "
    ).strip().strip('"')

    test_folder = Path(folder_path).resolve()

    if not test_folder.is_dir():
        print("Geçersiz klasör!")
        return

    detected_files = []
    detected_lock = Lock()
    file_detected = Event()

    def on_file_detected(file_path: Path):

        file_path = Path(file_path)

        if not file_path.is_file():
            return

        with detected_lock:

            detected_files.append(file_path)

            print(
                f"Yeni dosya algılandı: {file_path.name}"
            )

            file_detected.set()

    handler = OrganizerEventHandler(
        test_folder,
        on_file_detected
    )

    watcher = FolderWatcher(
        test_folder,
        handler
    )

    try:

        print("\n1. WATCHER BAŞLATILIYOR...")

        watcher.start()

        print("Watcher durumu:", watcher.is_running)

        if not watcher.is_running:
            print("TEST BAŞARISIZ: Watcher başlatılamadı.")
            return

        print("\n2. DOSYA ALGILAMA TESTİ")

        print("Test klasörüne yeni bir dosya kopyala.")
        print("60 saniye boyunca bekleniyor...\n")

        detected = file_detected.wait(timeout=60)

        if detected:

            print("\n3. ALGILANAN DOSYALAR")

            with detected_lock:
                results = list(detected_files)

            for file_path in results:
                print("-", file_path.name)

            print("\nAlgılama sayısı:", len(results))

            print("\nTEST BAŞARILI")
            print("Watcher yeni dosyayı algıladı.")

        else:

            print("\nTEST BAŞARISIZ")
            print("60 saniye içerisinde dosya algılanmadı.")

    except Exception as error:

        print("\nTEST HATASI:", error)

    finally:

        print("\n4. WATCHER KAPATILIYOR...")

        watcher.stop()

        print("Watcher durumu:", watcher.is_running)

        if not watcher.is_running:
            print("Watcher düzgün kapatıldı.")
        else:
            print("UYARI: Watcher hâlâ çalışıyor.")


if __name__ == "__main__":
    main()
