
import unittest
from pathlib import Path

from organizer.rollback import (
    load_history,
    rollback_operation,
)


class TestRollbackIdempotency(unittest.TestCase):

    def test_same_operation_twice(self):
        root_input = input(
            "\nGeri almak istediğin ana klasörün adresini gir: "
        ).strip().strip('"')

        root_folder = Path(root_input).resolve()

        if not root_folder.is_dir():
            self.fail("Girilen klasör bulunamadı!")

        project_root = Path(__file__).resolve().parents[3]

        history_path = (
                project_root
                / "data"
                / "history_recovered.jsonl"
        )

        history = load_history(history_path)

        operations = {}

        for record in history:
            if (
                record.get("event") == "operation_started"
                and Path(record.get("source_folder", "")).resolve()
                == root_folder
            ):
                operations[record["operation_id"]] = 0

        for record in history:
            if (
                record.get("event") == "file_move_completed"
                and record.get("operation_id") in operations
            ):
                operations[record["operation_id"]] += 1

        available_operations = {
            operation_id: count
            for operation_id, count in operations.items()
            if count > 0
        }

        if not available_operations:
            self.fail("Bu klasör için işlem geçmişi bulunamadı!")

        print("\nİşlemler:")

        operation_ids = list(available_operations.keys())

        for index, operation_id in enumerate(operation_ids, start=1):
            print(
                f"{index}. {operation_id} "
                f"({available_operations[operation_id]} dosya)"
            )

        selection = int(
            input("\nTest etmek istediğin işlem numarası: ")
        )

        if selection < 1 or selection > len(operation_ids):
            self.fail("Geçersiz işlem numarası!")

        operation_id = operation_ids[selection - 1]

        print("\n1. İLK ROLLBACK ÇALIŞTIRILIYOR")

        first_result = rollback_operation(
            operation_id,
            history_path
        )

        print(first_result)

        self.assertEqual(
            len(first_result["failed"]),
            0,
            "İlk rollback sırasında hata oluştu!"
        )

        print("\n2. AYNI ID İLE İKİNCİ ROLLBACK ÇALIŞTIRILIYOR")

        second_result = rollback_operation(
            operation_id,
            history_path
        )

        print(second_result)

        self.assertEqual(
            second_result["successful"],
            [],
            "İkinci çalıştırmada dosyalar tekrar geri alınmış!"
        )

        self.assertEqual(
            second_result["failed"],
            [],
            "İkinci çalıştırmada beklenmeyen hata oluştu!"
        )

        self.assertEqual(
            second_result["removed_directories"],
            [],
            "İkinci çalıştırmada tekrar klasör silinmiş!"
        )

        print("\nIDEMPOTENCY TESTİ BAŞARILI!")


if __name__ == "__main__":
    unittest.main()
