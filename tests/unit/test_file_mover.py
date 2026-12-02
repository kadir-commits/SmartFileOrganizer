
from pathlib import Path
import uuid

from core.engine import OrganizerEngine


def test_file_mover(user_path: str):

    source_folder = Path(user_path).resolve()

    if not source_folder.is_dir():
        raise NotADirectoryError(source_folder)

    original_files = [
        file for file in source_folder.iterdir()
        if file.is_file()
    ]

    if not original_files:
        print("Klasörde taşınabilecek dosya bulunamadı.")
        return

    print("\nBULUNAN DOSYALAR")

    for file in original_files:
        print("-", file.name)

    print(f"\nToplam dosya: {len(original_files)}")

    choice = input(
        "\nBu dosyaların taşınmasını onaylıyor musun? (e/h): "
    ).strip().lower()

    if choice != "e":
        print("İşlem iptal edildi.")
        return

    history_path = (
        source_folder.parent
        / f"file_mover_history_{uuid.uuid4().hex[:8]}.jsonl"
    )

    engine = OrganizerEngine(
        source_folder=source_folder,
        history_path=history_path
    )

    try:
        print("\n1. ENGINE.RUN BAŞLATILIYOR...")

        engine.config["auto_organize"] = False

        engine.start()

        engine.config["auto_organize"] = True

        result = engine.run_scan()

        print("\n2. TARAMA SONUCU")
        print(result)

        if result["queued"] == 0:
            print("Taşınacak dosya bulunamadı.")
            return

        engine.task_manager.wait_until_empty()

        status = engine.get_status()
        task_status = status["task_manager"]

        print("\n3. ENGINE DURUMU")
        print(status)

        print("\n4. DOSYA TAŞIMA SONUCU")

        print(
            "Tamamlanan görev:",
            task_status["completed_tasks"]
        )

        print(
            "Başarısız görev:",
            task_status["failed_tasks"]
        )

        print(
            "Bekleyen görev:",
            task_status["pending_tasks"]
        )

        print(
            "Aktif görev:",
            task_status["active_tasks"]
        )

        print("\n5. KAYNAK DOSYA KONTROLÜ")

        remaining_files = [
            file for file in original_files
            if file.exists()
        ]

        moved_count = len(original_files) - len(remaining_files)

        print("Başlangıç dosyası:", len(original_files))
        print("Kaynağından taşınan:", moved_count)
        print("Kaynakta kalan:", len(remaining_files))

        for file in remaining_files:
            print("KAYNAKTA KALDI:", file.name)

        if (
            task_status["completed_tasks"] == result["queued"]
            and task_status["failed_tasks"] == 0
            and not remaining_files
        ):
            print("\nFILE MOVER TEST BAŞARILI!")
        else:
            print("\nFILE MOVER TEST BAŞARISIZ!")

    except Exception as error:
        print("\nTEST HATASI:", error)

    finally:
        print("\n6. ENGINE KAPATILIYOR...")
        engine.stop()
        print("Engine kapatıldı.")

        print("İşlem geçmişi:", history_path)


if __name__ == "__main__":

    path = input(
        "Düzenlenecek klasörün yolunu gir: "
    ).strip().strip('"')

    test_file_mover(path)
