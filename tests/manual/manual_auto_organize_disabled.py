
from multiprocessing import Process
from pathlib import Path
import time
import uuid

from core.engine_server import EngineServer
from core.ipc import IPCClient
from core.config_manager import load_config, save_config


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


def test_auto_organize_disabled():

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_path / f"disabled_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    # Benzersiz test dosyaları.
    startup_file = source_folder / (
        f"startup_test_{uuid.uuid4().hex[:8]}.txt"
    )

    new_file = source_folder / (
        f"watcher_test_{uuid.uuid4().hex[:8]}.txt"
    )

    # Engine başlamadan önce dosya oluştur.
    startup_file.write_text(
        "Startup test.",
        encoding="utf-8"
    )

    config = load_config()
    previous_value = config["auto_organize"]

    client = None
    server_process = None

    try:

        # 1. AUTO ORGANIZE KAPAT
        print("\n1. AUTO ORGANIZE DEVRE DIŞI BIRAKILIYOR...")

        config["auto_organize"] = False
        save_config(config)

        # 2. ENGINE SERVER BAŞLAT
        print("\n2. ENGINE SERVER BAŞLATILIYOR...")

        server_process = Process(
            target=run_server,
            args=(source_folder,)
        )

        server_process.start()
        client = connect_client()

        print("Client bağlandı.")

        # 3. STARTUP SCAN KONTROLÜ
        print("\n3. STARTUP SCAN KONTROLÜ")

        time.sleep(3)

        if startup_file.exists():
            print("TEST BAŞARILI: Başlangıç dosyası taşınmadı.")
        else:
            print("TEST BAŞARISIZ: Başlangıç dosyası taşındı!")

        # 4. WATCHER KONTROLÜ
        print("\n4. WATCHER KONTROLÜ")

        new_file.write_text(
            "Watcher test.",
            encoding="utf-8"
        )

        time.sleep(8)

        if new_file.exists():
            print("TEST BAŞARILI: Yeni dosya taşınmadı.")
        else:
            print("TEST BAŞARISIZ: Yeni dosya taşındı!")

        # 5. ENGINE STATUS
        print("\n5. ENGINE STATUS")

        response = send_command(client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Engine status alınamadı.")
            return

        engine_data = response["data"]
        task_status = engine_data["task_manager"]

        # 6. SONUÇ KONTROLÜ
        print("\n6. TEST SONUCU")

        success = (
            startup_file.is_file()
            and new_file.is_file()
            and engine_data["engine_state"] == "running"
            and engine_data["watcher_running"]
            and task_status["completed_tasks"] == 0
            and task_status["failed_tasks"] == 0
            and task_status["pending_tasks"] == 0
            and task_status["active_tasks"] == 0
        )

        if success:
            print("\nAUTO ORGANIZE DISABLED TEST BAŞARILI!")
            print("Başlangıç taraması dosyayı taşımadı.")
            print("Watcher yeni dosyayı taşımadı.")
            print("Bekleyen veya tamamlanan görev oluşmadı.")

        else:
            print("\nAUTO ORGANIZE DISABLED TEST BAŞARISIZ!")
            print("Startup dosyası mevcut:", startup_file.exists())
            print("Watcher dosyası mevcut:", new_file.exists())
            print("Görev durumu:", task_status)

    finally:

        # 7. ENGINE KAPAT
        print("\n7. ENGINE STOP")

        if client is not None:

            try:
                response = send_command(client, "stop")
                print(response)

            except (OSError, ConnectionError, RuntimeError) as error:
                print("Stop komutu gönderilemedi:", error)

            finally:
                client.close()

        if server_process is not None:

            server_process.join(timeout=15)

            if server_process.is_alive():
                print("Server kapanmadı, zorla sonlandırılıyor.")
                server_process.terminate()
                server_process.join()

        # 8. CONFIG GERİ YÜKLE
        print("\n8. CONFIG GERİ YÜKLEME")

        config["auto_organize"] = previous_value
        save_config(config)

        print(
            "Önceki auto_organize ayarı geri yüklendi:",
            previous_value
        )

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_auto_organize_disabled()
