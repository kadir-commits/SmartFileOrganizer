
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
import organizer.rollback as rollback_module
import core.rollback_protection as protection_module
from unittest.mock import patch
from organizer.rollback import rollback_operation


class TestRollbackRecovery(unittest.TestCase):

    def calculate_hash(self, path: Path) -> str:
        sha256 = hashlib.sha256()

        with path.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                sha256.update(chunk)

        return sha256.hexdigest()

    def create_interrupted_rollback(
        self,
        root: Path,
        destination_still_exists: bool
    ):
        operation_id = "recovery-test-operation"

        source = root / "recovery_test.txt"

        category_folder = root / "documents"
        category_folder.mkdir()

        destination = category_folder / "recovery_test.txt"

        temporary = root / ".rollback_recovery_test.tmp"

        content = b"SMART FILE ORGANIZER RECOVERY TEST"

        # Hedef dosyayı oluştur.
        destination.write_bytes(content)

        expected_hash = self.calculate_hash(destination)

        # Rollback sırasında oluşturulmuş geçici dosyayı simüle et.
        temporary.write_bytes(content)

        # os.link ile kaynak dosyayı oluştur.
        # İki yol aynı dosya nesnesini gösterecek.
        os.link(temporary, source)

        # İkinci kesinti senaryosunda hedef dosya zaten silinmiş.
        if not destination_still_exists:
            destination.unlink()

        history_path = root / "history.jsonl"

        records = [
            {
                "operation_id": operation_id,
                "event": "operation_started",
                "source_folder": str(root)
            },
            {
                "operation_id": operation_id,
                "event": "file_move_completed",
                "source_path": str(source),
                "destination_path": str(destination),
                "sha256": expected_hash
            },
            {
                "operation_id": operation_id,
                "event": "file_move_rollback_started",
                "source_path": str(source),
                "destination_path": str(destination),
                "temporary_path": str(temporary),
                "sha256": expected_hash
            },
            {
                "operation_id": operation_id,
                "event": "operation_finished",
                "status": "completed"
            }
        ]

        with history_path.open("w", encoding="utf-8") as file:
            for record in records:
                file.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

        return (
            operation_id,
            source,
            destination,
            temporary,
            history_path,
            expected_hash
        )

    def test_recovery_after_source_created(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            root = Path(temp_dir)

            scenarios = [
                (True, "Hedef dosya hâlâ mevcut"),
                (False, "Hedef dosya zaten silinmiş")
            ]

            for index, (destination_exists, description) in enumerate(
                scenarios
            ):

                with self.subTest(scenario=description):

                    test_root = root / f"scenario_{index}"
                    test_root.mkdir()

                    (
                        operation_id,
                        source,
                        destination,
                        temporary,
                        history_path,
                        expected_hash
                    ) = self.create_interrupted_rollback(
                        test_root,
                        destination_exists
                    )

                    # Kesinti öncesi durumun doğru olduğunu doğrula.
                    self.assertTrue(source.exists())
                    self.assertTrue(temporary.exists())

                    self.assertTrue(
                        os.path.samefile(source, temporary)
                    )

                    print(f"\nRECOVERY SENARYOSU: {description}")

                    result = rollback_operation(
                        operation_id,
                        history_path
                    )

                    print(result)

                    # Recovery başarılı olmalı.
                    self.assertEqual(result["failed"], [])

                    self.assertEqual(
                        result["successful"],
                        [str(source)]
                    )

                    # Kaynak dosya korunmalı.
                    self.assertTrue(source.is_file())

                    self.assertEqual(
                        self.calculate_hash(source),
                        expected_hash
                    )

                    # Hedef dosya artık bulunmamalı.
                    self.assertFalse(destination.exists())

                    # Geçici dosya temizlenmeli.
                    self.assertFalse(temporary.exists())

            print("\nRECOVERY TESTİ BAŞARILI!")

    def test_completed_rollback_cleans_temporary_file_on_retry(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            original_unlink = Path.unlink

            def fail_temporary_unlink(path, *args, **kwargs):
                if path == temporary:
                    raise PermissionError(
                        "Simulated temporary file cleanup failure"
                    )

                return original_unlink(path, *args, **kwargs)

            # İlk rollback sırasında yalnızca geçici dosyanın
            # silinmesini engelliyoruz.
            with patch.object(
                    Path,
                    "unlink",
                    fail_temporary_unlink
            ):
                first_result = rollback_operation(
                    operation_id,
                    history_path
                )

            # Dosya geri yüklenmiş ve hedef kaldırılmış olmalı.
            self.assertTrue(source.is_file())
            self.assertFalse(destination.exists())

            # Temizlik başarısız olduğu için geçici dosya kalmalı.
            self.assertTrue(temporary.exists())

            # İkinci rollback'i normal şekilde çalıştırıyoruz.
            second_result = rollback_operation(
                operation_id,
                history_path
            )

            # Beklentimiz: ikinci çalıştırma temizlik yapmalı.
            self.assertFalse(temporary.exists())

            self.assertEqual(second_result["failed"], [])
            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

    def test_cleanup_rejects_temporary_file_with_different_inode(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            # Rollback'in tamamlandığını history üzerinde simüle et.
            with history_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps({
                    "operation_id": operation_id,
                    "event": "file_move_rolled_back",
                    "source_path": str(source),
                    "destination_path": str(destination),
                    "sha256": expected_hash
                }) + "\n")

            # Aynı içeriğe sahip ama farklı inode'a ait dosya oluştur.
            temporary.unlink()
            temporary.write_bytes(source.read_bytes())

            self.assertEqual(
                self.calculate_hash(temporary),
                expected_hash
            )

            self.assertFalse(
                os.path.samefile(source, temporary)
            )

            result = rollback_operation(
                operation_id,
                history_path
            )

            # Dosya silinmemeli ve hata raporlanmalı.
            self.assertEqual(len(result["failed"]), 0)
            self.assertEqual(len(result["cleanup_failed"]), 1)
            self.assertTrue(source.exists())
            self.assertTrue(temporary.exists())

    def test_cleanup_rejects_temporary_file_with_wrong_hash(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            with history_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps({
                    "operation_id": operation_id,
                    "event": "file_move_rolled_back",
                    "source_path": str(source),
                    "destination_path": str(destination),
                    "sha256": expected_hash
                }) + "\n")

            # Hard-link üzerinden içeriği değiştiriyoruz.
            # Böylece hem source hem temporary aynı inode'u
            # göstermeye devam ediyor, fakat hash artık farklı.
            temporary.write_bytes(b"MODIFIED CONTENT")

            self.assertTrue(
                os.path.samefile(source, temporary)
            )

            self.assertNotEqual(
                self.calculate_hash(temporary),
                expected_hash
            )

            result = rollback_operation(
                operation_id,
                history_path
            )

            # Hash doğrulaması başarısız olmalı.
            self.assertEqual(len(result["failed"]), 0)
            self.assertEqual(len(result["cleanup_failed"]), 1)
            self.assertTrue(source.exists())
            self.assertTrue(temporary.exists())

    def test_recovery_after_rollback_started_before_source_created(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            # Kesintiyi, rollback_started kaydından sonra
            # fakat kaynak dosya oluşturulmadan önce simüle et.
            source.unlink()

            # Kesinti sonrası beklenen başlangıç durumu.
            self.assertFalse(source.exists())
            self.assertTrue(destination.exists())
            self.assertTrue(temporary.exists())

            result = rollback_operation(
                operation_id,
                history_path
            )

            # Recovery başarılı olmalı.
            self.assertEqual(result["failed"], [])
            self.assertEqual(
                result["successful"],
                [str(source)]
            )

            # Kaynak dosya doğru içerikle oluşturulmalı.
            self.assertTrue(source.is_file())
            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

            # Hedef ve geçici dosya temizlenmeli.
            self.assertFalse(destination.exists())
            self.assertFalse(temporary.exists())

    def test_recovery_after_destination_unlink_failure(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            original_unlink = Path.unlink

            def fail_destination_unlink(path, *args, **kwargs):
                if path == destination:
                    raise PermissionError(
                        "Simulated destination deletion failure"
                    )

                return original_unlink(path, *args, **kwargs)

            # İlk denemede yalnızca hedef dosyanın silinmesini engelle.
            with patch.object(
                Path,
                "unlink",
                fail_destination_unlink
            ):
                first_result = rollback_operation(
                    operation_id,
                    history_path
                )

            # İlk denemede hata raporlanmalı.
            self.assertEqual(len(first_result["failed"]), 1)

            # Kaynak ve hedef dosyalar korunmuş olmalı.
            self.assertTrue(source.is_file())
            self.assertTrue(destination.is_file())

            # Kaynak ile geçici dosya aynı dosya nesnesi olmalı.
            self.assertTrue(
                os.path.samefile(source, temporary)
            )

            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

            # İkinci denemede artık silme engeli yok.
            second_result = rollback_operation(
                operation_id,
                history_path
            )

            # Kurtarma başarılı olmalı.
            self.assertEqual(second_result["failed"], [])
            self.assertEqual(second_result["cleanup_failed"], [])

            self.assertTrue(source.is_file())
            self.assertFalse(destination.exists())
            self.assertFalse(temporary.exists())

            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

    def test_recovery_after_rollback_history_write_failure(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            original_save_history = rollback_module.save_history

            def fail_rollback_completion(record, path):
                if record.get("event") == "file_move_rolled_back":
                    raise OSError("Simulated history write failure")

                return original_save_history(record, path)

            # İlk denemede yalnızca tamamlanma kaydını engelle.
            with patch.object(
                    rollback_module,
                    "save_history",
                    side_effect=fail_rollback_completion
            ):
                first_result = rollback_operation(
                    operation_id,
                    history_path
                )

            # Fiziksel rollback gerçekleşmiş olmalı.
            self.assertEqual(len(first_result["failed"]), 1)
            self.assertTrue(source.is_file())
            self.assertFalse(destination.exists())
            self.assertTrue(temporary.exists())

            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

            # History içerisinde tamamlanma kaydı bulunmamalı.
            records = [
                json.loads(line)
                for line in history_path.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]

            self.assertFalse(any(
                record.get("event") == "file_move_rolled_back"
                for record in records
            ))

            # İkinci denemede geçmiş kaydı normal yazılabilmeli.
            second_result = rollback_operation(
                operation_id,
                history_path
            )

            self.assertEqual(second_result["failed"], [])
            self.assertEqual(second_result["cleanup_failed"], [])
            self.assertTrue(source.is_file())
            self.assertFalse(destination.exists())
            self.assertFalse(temporary.exists())

            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )

            # Tamamlanma kaydı artık history içerisinde bulunmalı.
            records = [
                json.loads(line)
                for line in history_path.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]

            self.assertTrue(any(
                record.get("event") == "file_move_rolled_back"
                for record in records
            ))

    def test_recovery_after_protection_save_failure(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            protection_path = root / "rollback_protection.json"
            original_replace = Path.replace

            def fail_protection_replace(path, target):
                if path == protection_path.with_suffix(".tmp"):
                    raise PermissionError(
                        "Simulated protection file save failure"
                    )

                return original_replace(path, target)

            # Her iki denemede de testin kendi koruma dosyasını kullan.
            with patch.object(
                    protection_module,
                    "ROLLBACK_PROTECTION_PATH",
                    protection_path
            ):
                # İlk deneme: koruma kaydının yazılmasını engelle.
                with patch.object(
                        Path,
                        "replace",
                        fail_protection_replace
                ):
                    first_result = rollback_operation(
                        operation_id,
                        history_path
                    )

                # İlk deneme başarısız olmalı.
                self.assertEqual(len(first_result["failed"]), 1)

                # İki dosya da korunmalı.
                self.assertTrue(source.is_file())
                self.assertTrue(destination.is_file())
                self.assertTrue(temporary.is_file())

                self.assertEqual(
                    self.calculate_hash(source),
                    expected_hash
                )

                records = protection_module.load_protection_records()
                self.assertEqual(records, [])

                # İkinci deneme: artık dosya yazımına engel yok.
                second_result = rollback_operation(
                    operation_id,
                    history_path
                )

                self.assertEqual(second_result["failed"], [])
                self.assertTrue(source.is_file())
                self.assertFalse(destination.exists())
                self.assertFalse(temporary.exists())

                self.assertEqual(
                    self.calculate_hash(source),
                    expected_hash
                )

                # Yalnızca bu testin koruma kaydı bulunmalı.
                records = protection_module.load_protection_records()
                self.assertEqual(len(records), 1)

    def test_recovery_after_rollback_started_history_write_failure(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            (
                operation_id,
                source,
                destination,
                temporary,
                history_path,
                expected_hash
            ) = self.create_interrupted_rollback(
                root,
                destination_still_exists=True
            )

            # Mevcut kesintiyi temizle: rollback henüz başlamamış olmalı.
            source.unlink()
            temporary.unlink()

            records = [
                json.loads(line)
                for line in history_path.read_text(encoding="utf-8").splitlines()
            ]

            records = [
                record for record in records
                if record.get("event") != "file_move_rollback_started"
            ]

            with history_path.open("w", encoding="utf-8") as file:
                for record in records:
                    file.write(json.dumps(record, ensure_ascii=False) + "\n")

            original_save_history = rollback_module.save_history
            calls = []

            def fail_rollback_started(record, path):
                calls.append(record.get("event"))

                if record.get("event") == "file_move_rollback_started":
                    raise OSError("Simulated rollback start history failure")

                return original_save_history(record, path)

            with patch.object(
                    rollback_module,
                    "save_history",
                    side_effect=fail_rollback_started
            ):
                first_result = rollback_operation(
                    operation_id,
                    history_path
                )

            # Başlangıç kaydı yazılmaya çalışılmış olmalı.
            self.assertIn("file_move_rollback_started", calls)

            # İlk işlem başarısız olmalı.
            self.assertEqual(len(first_result["failed"]), 1)

            # Hedef korunmalı, kaynak henüz oluşturulmamalı.
            self.assertFalse(source.exists())
            self.assertTrue(destination.is_file())

            self.assertEqual(
                self.calculate_hash(destination),
                expected_hash
            )

            # Başarısız başlangıçtan sahipsiz geçici dosya kalmamalı.
            temporary_files = list(root.glob(".rollback_*.tmp"))
            self.assertEqual(temporary_files, [])

            # İkinci deneme normal çalışmalı.
            second_result = rollback_operation(
                operation_id,
                history_path
            )

            self.assertEqual(second_result["failed"], [])
            self.assertEqual(second_result["cleanup_failed"], [])

            self.assertTrue(source.is_file())
            self.assertFalse(destination.exists())

            self.assertEqual(
                self.calculate_hash(source),
                expected_hash
            )


    def test_malformed_legacy_history_blocks_legacy_operation_rollbacks(self):

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            operations = []
            records = []

            for operation_id in ("operation-A", "operation-B"):
                source = root / f"{operation_id}.txt"

                category_folder = root / f"documents_{operation_id}"
                category_folder.mkdir()

                destination = category_folder / source.name
                content = f"Content for {operation_id}".encode()

                destination.write_bytes(content)

                expected_hash = self.calculate_hash(destination)

                records.extend([
                    {
                        "operation_id": operation_id,
                        "event": "operation_started",
                        "source_folder": str(root)
                    },
                    {
                        "operation_id": operation_id,
                        "event": "file_move_completed",
                        "source_path": str(source),
                        "destination_path": str(destination),
                        "sha256": expected_hash
                    },
                    {
                        "operation_id": operation_id,
                        "event": "operation_finished",
                        "status": "completed"
                    }
                ])

                operations.append((operation_id, source, destination))

                # İki operasyon arasına bozuk kayıt ekle.
                if operation_id == "operation-A":
                    records.append(None)

            history_path = root / "history.jsonl"

            with history_path.open("w", encoding="utf-8") as file:
                for record in records:
                    if record is None:
                        file.write('{"operation_id": "broken",\n')
                    else:
                        file.write(
                            json.dumps(record, ensure_ascii=False) + "\n"
                        )

            for operation_id, source, destination in operations:

                with self.subTest(operation=operation_id):

                    with self.assertRaisesRegex(
                        ValueError,
                        "bozuk kayıt: 4"
                    ):
                        rollback_operation(
                            operation_id,
                            history_path
                        )

                    # Geri alma başlamamış olmalı.
                    self.assertFalse(source.exists())
                    self.assertTrue(destination.is_file())

if __name__ == "__main__":
    unittest.main()
