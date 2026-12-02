
from multiprocessing import Process
from pathlib import Path
import time
import uuid

from core.engine_server import EngineServer
from core.ipc import IPCClient


def run_server(source_folder):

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


def test_stop_pending_tasks():

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_path / f"stop_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    try:

        # 1. SERVER BAŞLAT
        print("\n1. SERVER BAŞLATILIYOR...")

        server_process.start()
        client = connect_client()

        print("Client bağlandı.")

        # 2. ENGINE DURAKLAT
        print("\n2. ENGINE DURAKLATILIYOR...")

        response = send_command(client, "pause")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Engine duraklatılamadı.")
            return

        # 3. TEST DOSYALARINI OLUŞTUR
        print("\n3. TEST DOSYALARI OLUŞTURULUYOR...")

        filenames = [
            f"stop_test_{uuid.uuid4().hex[:8]}.txt"
            for _ in range(3)
        ]

        for filename in filenames:

            (source_folder / filename).write_text(
                "Stop pending tasks test.",
                encoding="utf-8"
            )

        # 4. MANUEL SCAN
        print("\n4. SCAN ÇALIŞTIRILIYOR...")

        response = send_command(client, "scan")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Scan komutu başarısız.")
            return

        # 5. KUYRUK KONTROLÜ
        print("\n5. TASK QUEUE KONTROLÜ...")

        response = send_command(client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Status alınamadı.")
            return

        task_status = response["data"]["task_manager"]

        if task_status["pending_tasks"] != 3:
            print("TEST BAŞARISIZ: Kuyrukta 3 görev bulunamadı.")
            print("Görev durumu:", task_status)
            return

        if task_status["active_tasks"] != 0:
            print("TEST BAŞARISIZ: Beklenmeyen aktif görev var.")
            print("Görev durumu:", task_status)
            return

        print("TEST BAŞARILI: Üç görev de kuyrukta bekliyor.")

        # 6. ENGINE STOP
        print("\n6. ENGINE STOP KOMUTU GÖNDERİLİYOR...")

        response = send_command(client, "stop")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Stop komutu başarısız.")
            return

        client.close()
        client = None

        # 7. SERVER KAPANIŞI
        print("\n7. SERVER KAPANMASI BEKLENİYOR...")

        server_process.join(timeout=30)

        if server_process.is_alive():

            print("TEST BAŞARISIZ: Server zamanında kapanmadı.")

            server_process.terminate()
            server_process.join()
            return

        if server_process.exitcode != 0:
            print("TEST BAŞARISIZ: Server hatalı çıkış yaptı.")
            print("Exit code:", server_process.exitcode)
            return

        print("TEST BAŞARILI: Server düzgün kapandı.")

        # 8. DOSYALARIN KONTROLÜ
        print("\n8. DOSYA KONTROLÜ...")

        destination_folder = source_folder / "documents"

        successful_files = [
            filename
            for filename in filenames
            if (destination_folder / filename).is_file()
        ]

        missing_files = [
            filename
            for filename in filenames
            if not (destination_folder / filename).is_file()
        ]

        print("Başarıyla taşınan:", successful_files)
        print("Eksik dosyalar:", missing_files)

        if (
            len(successful_files) == 3
            and not missing_files
        ):

            print("\nSTOP PENDING TASKS TEST BAŞARILI!")

        else:

            print("\nSTOP PENDING TASKS TEST BAŞARISIZ!")

    finally:

        if client is not None:
            client.close()

        if server_process.is_alive():
            server_process.terminate()
            server_process.join()

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_stop_pending_tasks()
