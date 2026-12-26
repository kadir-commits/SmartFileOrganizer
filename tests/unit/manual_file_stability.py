
import time
from pathlib import Path

from organizer.file_validator import (
    check_file_stability,
    verify_file_stability
)


def test_file_stability():

    user_path = input(
        "Test dosyasının yolunu gir: "
    ).strip().strip('"')

    file_path = Path(user_path).resolve()

    if not file_path.is_file():
        print("Dosya bulunamadı!")
        return

    print("\n1. DOSYA BİLGİLERİ")

    try:
        file_info = check_file_stability(file_path)

        if file_info is None:
            print("Dosya bilgileri alınamadı!")
            return

    except Exception as error:
        print("Dosya kontrol hatası:", error)
        return

    print("Dosya:", file_path.name)
    print("İlk boyut:", file_info["size"], "byte")

    print("\n2. KARARLILIK KONTROLÜ BAŞLIYOR...")

    start_time = time.monotonic()
    timeout = 120

    changed_count = 0

    while True:

        if time.monotonic() - start_time > timeout:
            print("\nTEST ZAMAN AŞIMINA UĞRADI.")
            break

        if not file_path.exists():
            print("\nTEST BAŞARISIZ")
            print("Dosya artık mevcut değil.")
            break

        try:
            result = verify_file_stability(file_info)

        except Exception as error:
            print("\nTEST HATASI:", error)
            break

        if result == "not_due":
            time.sleep(0.2)
            continue

        if result == "changed":
            changed_count += 1

            print(
                "Dosya değişti. Kontrol yeniden başlatıldı.",
                f"(Değişim sayısı: {changed_count})"
            )

            continue

        if result == "stable":
            print("\nTEST BAŞARILI")
            print("Dosya kararlı durumda.")
            print("Boyut:", file_path.stat().st_size, "byte")
            print("Değişim sayısı:", changed_count)
            break

        if result == "missing":
            print("\nTEST BAŞARISIZ")
            print("Dosya artık mevcut değil.")
            break

        print("\nBEKLENMEYEN SONUÇ:", result)
        break


if __name__ == "__main__":
    test_file_stability()
