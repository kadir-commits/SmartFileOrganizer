
from multiprocessing import Process
from pathlib import Path
import time
import uuid

from core.engine import OrganizerEngine
from core.engine_server import EngineServer
from core.ipc import IPCClient


# Kontrollü hata oluşturmak için test ortamına özel işlem.
def run_server(source_folder, error_filename):

    original_process_task = OrganizerEngine._process_task

    def controlled_process_task(engine, task):

        if Path(task["path"]).name == error_filename:
            raise RuntimeError("Simulated processing error.")

        return original_process_task(engine, task)

    OrganizerEngine._process_task = controlled_process_task

    server = EngineServer(source_folder=source_folder)

    try:
        server.start()
        print("EngineServer hazır.")
        server.serve()

    except Exception as error:
        print("Server hatası:", error)

    finally:
        server.stop()
        print("EngineServer kapatıldı.")


def connect_client():

    client = IPCClient()

    for _ in range(30):
        try:
            client.connect()
            return client
        except (OSError, ConnectionError):
            time.sleep(0.2)

    raise RuntimeError("EngineServer bağlantısı kurulamadı.")


def send_command(client, command):

    client.send({"command": command})
    return client.receive()


def test_engine_error_handling():

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_path / f"error_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    error_filename = f"error_test_{uuid.uuid4().hex[:8]}.txt"

    filenames = [
        "success_test_1.txt",
        error_filename,
        "success_test_2.txt"
    ]

    server_process = Process(
        target=run_server,
        args=(source_folder, error_filename)
    )

    client = None

    try:

        # 1. SERVER BAŞLAT
        print("\n1. SERVER BAŞLATILIYOR...")

        server_process.start()
        client = connect_client()

        # 2. ENGINE DURAKLAT
        print("\n2. ENGINE DURAKLATILIYOR...")

        print(send_command(client, "pause"))

        # 3. DOSYALARI OLUŞTUR
        print("\n3. TEST DOSYALARI OLUŞTURULUYOR...")

        for filename in filenames:
            (source_folder / filename).write_text(
                "Error handling test.",
                encoding="utf-8"
            )

        # 4. SCAN
        print("\n4. SCAN ÇALIŞTIRILIYOR...")

        print(send_command(client, "scan"))

        # 5. KUYRUK KONTROLÜ
        print("\n5. KUYRUK KONTROLÜ...")

        response = send_command(client, "status")
        print(response)

        task_status = response["data"]["task_manager"]

        if task_status["pending_tasks"] != 3:
            print("TEST BAŞARISIZ: Üç görev kuyruğa alınmadı.")
            return

        # 6. ENGINE RESUME
        print("\n6. ENGINE DEVAM ETTİRİLİYOR...")

        print(send_command(client, "resume"))

        # 7. GÖREVLERİN TAMAMLANMASINI BEKLE
        print("\n7. GÖREVLER BEKLENİYOR...")

        timeout = time.monotonic() + 20

        while time.monotonic() < timeout:

            response = send_command(client, "status")
            task_status = response["data"]["task_manager"]

            if (
                task_status["completed_tasks"]
                + task_status["failed_tasks"] == 3
                and task_status["pending_tasks"] == 0
                and task_status["active_tasks"] == 0
            ):
                break

            time.sleep(0.3)

        else:
            print("TEST BAŞARISIZ: Görevler zamanında tamamlanmadı.")
            print(task_status)
            return

        print(task_status)

        # 8. DOSYA KONTROLÜ
        print("\n8. DOSYA KONTROLÜ...")

        destination_folder = source_folder / "documents"

        for filename in filenames:

            source = source_folder / filename
            destination = destination_folder / filename

            print(
                filename,
                "->",
                "Taşındı" if destination.exists() else "Kaynakta kaldı"
            )

        successful_files = [
            name for name in filenames
            if (destination_folder / name).is_file()
        ]

        failed_file = source_folder / error_filename

        # 9. ENGINE DURUMU
        print("\n9. ENGINE DURUMU...")

        response = send_command(client, "status")
        print(response)

        engine_state = response["data"]["engine_state"]

        if (
            task_status["completed_tasks"] == 2
            and task_status["failed_tasks"] == 1
            and task_status["pending_tasks"] == 0
            and task_status["active_tasks"] == 0
            and len(successful_files) == 2
            and failed_file.is_file()
            and engine_state == "running"
        ):
            print("\nENGINE ERROR HANDLING TEST BAŞARILI!")

        else:
            print("\nENGINE ERROR HANDLING TEST BAŞARISIZ!")

        # 10. ENGINE STOP
        print("\n10. ENGINE STOP...")

        print(send_command(client, "stop"))

        client.close()
        client = None

        server_process.join(timeout=15)

    finally:

        if client is not None:
            client.close()

        if server_process.is_alive():
            server_process.terminate()
            server_process.join()

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_engine_error_handling()
