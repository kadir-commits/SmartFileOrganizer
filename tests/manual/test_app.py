
from pathlib import Path
import uuid

from core.engine import OrganizerEngine
from organizer.classifier import CATEGORIES


def test_engine():

    user_path = input(
        "Taranacak klasörün yolunu gir: "
    ).strip().strip('"')

    source_folder = Path(user_path).resolve()

    if not source_folder.is_dir():
        print("Geçersiz klasör yolu.")
        return

    # Yalnızca klasörün doğrudan içindeki dosyaları al.
    original_files = [
        file for file in source_folder.iterdir()
        if file.is_file()
    ]

    if not original_files:
        print("Seçilen klasörde dosya bulunamadı.")
        return

    print(f"\nBulunan dosya sayısı: {len(original_files)}")

    for file in original_files:
        print(" -", file.name)

    choice = input(
        "\nBu dosyaların düzenlenmesini onaylıyor musun? (e/h): "
    ).strip().lower()

    if choice != "e":
        print("İşlem iptal edildi.")
        return

    # Rollback geçmişini kaynak klasörün dışında tut.
    history_path = (
        source_folder.parent
        / f"smartfile_test_history_{uuid.uuid4().hex[:8]}.jsonl"
    )

    # Dosyaların beklenen kategorilerini belirle.
    expected_categories = {}

    for file in original_files:
        category = "other"

        for category_name, extensions in CATEGORIES.items():
            if file.suffix.lower() in extensions:
                category = category_name
                break

        expected_categories[file] = category

    # Hedef klasörlerde önceden bulunan dosyaları kaydet.
    previous_destinations = {}

    for category in set(expected_categories.values()):
        category_folder = source_folder / category

        if category_folder.is_dir():
            previous_destinations[category] = {
                file.name for file in category_folder.iterdir()
                if file.is_file()
            }
        else:
            previous_destinations[category] = set()

    engine = OrganizerEngine(
        source_folder=source_folder,
        history_path=history_path
    )

    try:
        print("\n1. ENGINE BAŞLATILIYOR...")

        # Başlangıç taramasını devre dışı bırak.
        engine.config["auto_organize"] = False
        engine.start()

        print("Engine hazır.")
        print(engine.get_status())

        print("\n2. MANUEL TARAMA BAŞLATILIYOR...")

        engine.config["auto_organize"] = True
        result = engine.run_scan()

        print("Tarama sonucu:", result)

        if result["queued"] == 0:
            print("Taşınacak dosya bulunamadı.")
            return

        operation_id = result["operation_id"]

        print("\n3. GÖREVLERİN TAMAMLANMASI BEKLENİYOR...")

        engine.task_manager.wait_until_empty()

        status = engine.get_status()
        task_status = status["task_manager"]

        print("\nEngine durumu:")
        print(status)

        if (
            task_status["failed_tasks"] != 0
            or task_status["pending_tasks"] != 0
            or task_status["active_tasks"] != 0
        ):
            print("\nTEST BAŞARISIZ: Bazı görevler tamamlanamadı.")
            return

        print("\n4. DOSYA TAŞIMA KONTROLÜ")

        moved_destinations = {}
        successful = 0

        for file, category in expected_categories.items():

            category_folder = source_folder / category

            previous_names = previous_destinations[category]

            new_files = []

            if category_folder.is_dir():
                new_files = [
                    item for item in category_folder.iterdir()
                    if item.is_file()
                    and item.name not in previous_names
                ]

            moved_file = None

            if not file.exists():
                for candidate in new_files:
                    if candidate.stem == file.stem:
                        moved_file = candidate
                        break

            if moved_file:
                moved_destinations[file] = moved_file
                successful += 1

                print(
                    f"{file.name} -> {category} -> BAŞARILI"
                )
            else:
                print(
                    f"{file.name} -> {category} -> KONTROL EDİLEMEDİ"
                )

        print(
            f"\nTaşıma sonucu: {successful}/{len(original_files)}"
        )

        print("\n5. ROLLBACK TESTİ")

        choice = input(
            "Bu işlemi geri almak ister misin? (e/h): "
        ).strip().lower()

        if choice == "e":

            rollback_result = engine.rollback(operation_id)

            print("\nRollback sonucu:")
            print(rollback_result)

            print("\n6. GERİ ALMA KONTROLÜ")

            restored = 0

            for original_file, destination_file in moved_destinations.items():

                if (
                    original_file.is_file()
                    and not destination_file.exists()
                ):
                    restored += 1
                    print(original_file.name, "-> GERİ ALINDI")
                else:
                    print(original_file.name, "-> KONTROL EDİLEMEDİ")

            print(
                f"\nGeri alma sonucu: {restored}/{len(moved_destinations)}"
            )

        else:
            print("Rollback atlandı.")

        print("\nTEST TAMAMLANDI.")

    except Exception as error:
        print(f"\nTest hatası: {error}")

    finally:
        print("\nEngine kapatılıyor...")
        engine.stop()
        print("Engine kapatıldı.")
        print("Test klasörü:", source_folder)
        print("İşlem geçmişi:", history_path)


if __name__ == "__main__":
    test_engine()
