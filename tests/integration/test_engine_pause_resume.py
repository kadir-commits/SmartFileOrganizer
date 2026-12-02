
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


def test_engine_pause_resume():

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_path / f"pause_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    try:

        # 1. ENGINE BAŞLAT
        print("\n1. ENGINE BAŞLATILIYOR...")

        server_process.start()
        client = connect_client()

        print("Client bağlandı.")

        # 2. ENGINE PAUSE
        print("\n2. ENGINE DURAKLATILIYOR...")

        response = send_command(client, "pause")
        print(response)

        # 3. TEST DOSYASI OLUŞTUR
        print("\n3. TEST DOSYASI OLUŞTURULUYOR...")

        filename = f"pause_resume_test_{uuid.uuid4().hex[:8]}.txt"
        source_file = source_folder / filename
        destination = source_folder / "documents" / filename

        source_file.write_text(
            "Pause resume integration test.",
            encoding="utf-8"
        )

        # Dosyanın algılanması ve kararlılık kontrolü için bekle.
        time.sleep(8)

        # 4. PAUSE KONTROLÜ
        print("\n4. PAUSE KONTROLÜ")

        response = send_command(client, "status")
        engine_state = response["data"]["engine_state"]

        if (
                engine_state == "paused"
                and source_file.exists()
                and not destination.exists()
        ):
            print("TEST BAŞARILI: Engine duraklatılmış ve dosya taşınmamış.")
        else:
            print("TEST BAŞARISIZ: Pause kontrolü başarısız.")
            print(response)
            return

        # 5. ENGINE RESUME
        print("\n5. ENGINE DEVAM ETTİRİLİYOR...")

        response = send_command(client, "resume")
        print(response)
        if response["status"] != "success":
            print("TEST BAŞARISIZ: Engine devam ettirilemedi.")
            return

        # 6. DOSYA TAŞIMA BEKLENİYOR
        print("\n6. DOSYA TAŞIMA KONTROLÜ")

        timeout = time.monotonic() + 20

        while time.monotonic() < timeout:

            if destination.is_file():
                print("Dosya başarıyla taşındı.")
                break

            time.sleep(0.25)

        else:
            print("TEST BAŞARISIZ: Dosya taşınamadı.")
            return

        # 7. STATUS
        print("\n7. ENGINE STATUS")

        response = send_command(client, "status")
        print(response)

        task_status = response["data"]["task_manager"]

        if (
            task_status["completed_tasks"] == 1
            and task_status["failed_tasks"] == 0
            and task_status["pending_tasks"] == 0
            and task_status["active_tasks"] == 0
        ):
            print("\nPAUSE / RESUME TEST BAŞARILI!")

        else:
            print("\nPAUSE / RESUME TEST BAŞARISIZ!")
            print(task_status)

        # 8. ENGINE STOP
        print("\n8. ENGINE STOP")

        response = send_command(client, "stop")
        print(response)

        client.close()
        client = None

    finally:

        if client is not None:
            client.close()

        server_process.join(timeout=15)

        if server_process.is_alive():
            server_process.terminate()
            server_process.join()

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_engine_pause_resume()
