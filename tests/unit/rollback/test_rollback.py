
import unittest
import hashlib
from pathlib import Path

from organizer.rollback import (
    load_history,
    rollback_operation
)


def calculate_hash(path: Path) -> str:
    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            sha256.update(chunk)

    return sha256.hexdigest()


class TestRollback(unittest.TestCase):

    def test_real_folder_rollback(self):

        root_input = input(
            "\nGeri almak istediğin ana klasörün adresini gir: "
        ).strip().strip('"')

        root = Path(root_input).expanduser().resolve()

        if not root.is_dir():
            self.fail(f"Klasör bulunamadı: {root}")

        # tests/unit/rollback -> ana proje klasörü
        project_root = Path(__file__).resolve().parents[3]
        history_path = project_root / "data" / "history.jsonl"

        if not history_path.is_file():
            self.fail(f"Geçmiş dosyası bulunamadı: {history_path}")

        records = load_history(history_path)

        operations = {}

        for record in records:

            if record.get("event") != "operation_started":
                continue

            if not record.get("source_folder"):
                continue

            if Path(record["source_folder"]).resolve() != root:
                continue

            operation_id = record["operation_id"]

            operation_records = [
                item for item in records
                if item.get("operation_id") == operation_id
            ]

            completed = [
                item for item in operation_records
                if item.get("event") == "file_move_completed"
            ]

            rolled_back = {
                str(Path(item["destination_path"]).resolve()).casefold()
                for item in operation_records
                if item.get("event") == "file_move_rolled_back"
            }

            pending = [
                item for item in completed
                if str(
                    Path(item["destination_path"]).resolve()
                ).casefold() not in rolled_back
            ]

            if pending:
                operations[operation_id] = {
                    "record": record,
                    "pending": pending
                }

        if not operations:
            self.fail(
                "Bu klasöre ait geri alınabilecek işlem bulunamadı."
            )

        print("\nGeri alınabilecek işlemler:")

        operation_ids = list(operations.keys())

        for index, operation_id in enumerate(operation_ids, start=1):

            operation = operations[operation_id]

            print(
                f"{index}. {operation_id} "
                f"({len(operation['pending'])} dosya)"
            )

        selection = input(
            "\nGeri almak istediğin işlem numarasını gir: "
        ).strip()

        if not selection.isdigit():
            self.fail("Geçersiz işlem numarası.")

        selected_index = int(selection) - 1

        if not 0 <= selected_index < len(operation_ids):
            self.fail("Geçersiz işlem numarası.")

        operation_id = operation_ids[selected_index]

        selected_operation = operations[operation_id]

        expected_files = []

        for record in selected_operation["pending"]:

            source = Path(record["source_path"])
            destination = Path(record["destination_path"])

            expected_files.append({
                "source": source,
                "destination": destination,
                "sha256": record.get("sha256")
            })

        input(
            "\nRollback başlayacak. "
            "Dosyaların geri alınmasını görmek için ENTER'a bas."
        )

        result = rollback_operation(
            operation_id,
            history_path
        )

        print("\n========== ROLLBACK SONUCU ==========")

        print("Geri alınan dosya:", len(result["successful"]))
        print("Başarısız dosya:", len(result["failed"]))
        print("Silinen boş klasör:", len(result["removed_directories"]))

        for path in result["successful"]:
            print("GERİ ALINDI:", path)

        for error in result["failed"]:
            print("HATA:", error)

        for folder in result["removed_directories"]:
            print("KLASÖR SİLİNDİ:", folder)

        for item in expected_files:

            source = item["source"]
            destination = item["destination"]
            expected_hash = item["sha256"]

            if source.exists() and not destination.exists():

                self.assertEqual(
                    calculate_hash(source),
                    expected_hash,
                    f"Dosya içeriği değişmiş: {source}"
                )

            elif source.exists() and destination.exists():

                self.fail(
                    f"Rollback sonrası iki dosya da mevcut: {source}"
                )

            else:
                self.fail(
                    f"Dosya eski konumuna dönemedi: {source}"
                )

        self.assertEqual(
            len(result["failed"]),
            0,
            "Bazı dosyalar geri alınamadı."
        )

        self.assertEqual(
            len(result["successful"]),
            len(expected_files)
        )

        print("\nROLLBACK TESTİ BAŞARILI!")


if __name__ == "__main__":
    unittest.main(verbosity=2)
