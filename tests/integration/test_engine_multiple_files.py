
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

    raise RuntimeError("Server bağlantısı kurulamadı.")


def send_command(client, command):

    client.send({"command": command})
    return client.receive()


def test_multiple_files():
    user_path = input("Test klasörünün yolunu gir: ").strip().strip('"')
    base_folder = Path(user_path).resolve()

    if not base_folder.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_folder / f"multiple_files_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    test_files = {
        "test.txt": "documents",
        "test.pdf": "documents",
        "test.png": "images",
        "test.mp3": "audio",
        "test.zip": "archives",
        "test.py": "development"
    }

    unique_id = uuid.uuid4().hex[:8]

    test_files = {
        f"{unique_id}_{filename}": category
        for filename, category in test_files.items()
    }

    try:

        # 1. SERVER BAŞLAT
        print("\n1. SERVER BAŞLATILIYOR")

        server_process.start()

        client = connect_client()

        print("Client bağlandı.")

        # 2. DOSYALARI OLUŞTUR
        print("\n2. DOSYALAR OLUŞTURULUYOR")

        for filename in test_files:

            file_path = source_folder / filename

            file_path.write_text(
                "SmartFile Organizer multiple file test.",
                encoding="utf-8"
            )

            print("Oluşturuldu:", filename)

        # 3. DOSYALARIN TAŞINMASINI BEKLE
        print("\n3. OTOMATİK ORGANİZASYON BEKLENİYOR")

        expected_files = {
            source_folder / category / filename
            for filename, category in test_files.items()
        }

        timeout = time.monotonic() + 30

        while time.monotonic() < timeout:

            if all(path.is_file() for path in expected_files):
                break

            time.sleep(0.25)

        # 4. SONUÇLARI KONTROL ET
        print("\n4. TEST SONUÇLARI")

        successful = 0
        failed = 0

        for filename, category in test_files.items():

            destination = source_folder / category / filename

            if destination.is_file():

                print(f"BAŞARILI: {filename} -> {category}")
                successful += 1

            else:

                print(f"BAŞARISIZ: {filename}")
                failed += 1

        print("\nTOPLAM SONUÇ")
        print("Başarılı:", successful)
        print("Başarısız:", failed)

        # 5. ENGINE STATUS
        print("\n5. ENGINE STATUS")

        print(send_command(client, "status"))

        # 6. SERVER STOP
        print("\n6. SERVER STOP")

        print(send_command(client, "stop"))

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


if __name__ == "__main__":
    test_multiple_files()
