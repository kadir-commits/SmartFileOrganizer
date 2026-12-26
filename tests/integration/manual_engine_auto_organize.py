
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


def test_automatic_organization():

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        print("Geçersiz klasör.")
        return

    # Test için izole klasör oluştur.
    source_folder = base_path / (
        f"automatic_test_{uuid.uuid4().hex[:8]}"
    )
    source_folder.mkdir()

    filename = f"test_file_{uuid.uuid4().hex[:8]}.txt"
    test_file = source_folder / filename
    destination = source_folder / "documents" / filename

    # Önceki config ayarını sakla.
    config = load_config()
    previous_value = config["auto_organize"]

    client = None
    server_process = None

    try:

        # 1. AUTO ORGANIZE AKTİFLEŞTİR
        print("\n1. AUTO ORGANIZE AKTİFLEŞTİRİLİYOR...")

        config["auto_organize"] = True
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

        # 3. ENGINE STATUS
        print("\n3. ENGINE STATUS TESTİ")

        response = send_command(client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Status alınamadı.")
            return

        engine_status = response["data"]

        if (
            engine_status["engine_state"] != "running"
            or not engine_status["watcher_running"]
        ):
            print("TEST BAŞARISIZ: Engine veya Watcher aktif değil.")
            return

        print("Engine ve Watcher aktif.")

        # 4. TEST DOSYASI OLUŞTUR
        print("\n4. TEST DOSYASI OLUŞTURULUYOR...")

        test_file.write_text(
            "SmartFile Organizer automatic test.",
            encoding="utf-8"
        )

        print("Oluşturulan dosya:", test_file)

        # 5. OTOMATİK TAŞIMA BEKLENİYOR
        print("\n5. OTOMATİK DOSYA TAŞIMA TESTİ")
        print("Dosyanın algılanması ve taşınması bekleniyor...")

        timeout = time.monotonic() + 25
        moved = False

        while time.monotonic() < timeout:

            if destination.is_file():
                moved = True
                break

            time.sleep(0.25)

        if moved:
            print("\nTEST BAŞARILI!")
            print("Dosya otomatik olarak taşındı.")
            print("Yeni konum:", destination)

        else:
            print("\nTEST BAŞARISIZ!")
            print("Dosya 25 saniye içinde taşınamadı.")
            print("Kaynak dosya mevcut:", test_file.exists())
            print("Hedef dosya mevcut:", destination.exists())

        # 6. ENGINE ÇALIŞMAYA DEVAM EDİYOR MU?
        print("\n6. ENGINE STATUS KONTROLÜ")

        response = send_command(client, "status")
        print(response)

        if response.get("status") == "success":

            engine_status = response["data"]

            if engine_status["engine_state"] == "running":
                print("Engine çalışmaya devam ediyor.")
            else:
                print("TEST BAŞARISIZ: Engine çalışmıyor.")

        else:
            print("TEST BAŞARISIZ: Status alınamadı.")

        # 7. TEST SONUCU
        print("\n7. TEST SONUCU")

        if (
            moved
            and destination.is_file()
            and not test_file.exists()
            and engine_status["engine_state"] == "running"
        ):
            print("AUTOMATIC ORGANIZATION TEST BAŞARILI!")
        else:
            print("AUTOMATIC ORGANIZATION TEST BAŞARISIZ!")

    finally:

        # 8. ENGINE SERVER KAPAT
        print("\n8. ENGINE STOP")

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

        # 9. CONFIG GERİ YÜKLE
        print("\n9. CONFIG GERİ YÜKLEME")

        config["auto_organize"] = previous_value
        save_config(config)

        print(
            "Önceki auto_organize ayarı geri yüklendi:",
            previous_value
        )

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_automatic_organization()
