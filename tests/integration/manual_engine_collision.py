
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

    raise RuntimeError("Client bağlantısı kurulamadı.")


def send_command(client, command):
    client.send({"command": command})
    return client.receive()


def test_engine_collision():
    user_path = input("Test klasörünün yolunu gir: ").strip().strip('"')
    base_folder = Path(user_path).resolve()

    if not base_folder.is_dir():
        print("Klasör bulunamadı!")
        return

    source_folder = base_folder / f"collision_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    destination_folder = source_folder / "documents"
    destination_folder.mkdir(exist_ok=True)

    filename = "collision_test.txt"

    original_file = destination_folder / filename
    incoming_file = source_folder / filename
    expected_new_file = destination_folder / "collision_test (1).txt"


    # Hedefte önceden bulunan dosya.
    original_file.write_text("ESKI DOSYA", encoding="utf-8")

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    try:
        print("\n1. SERVER BAŞLATILIYOR")

        server_process.start()
        client = connect_client()

        print("\n2. AYNI İSİMLİ KAYNAK DOSYA OLUŞTURULUYOR")

        incoming_file.write_text(
            "YENI DOSYA",
            encoding="utf-8"
        )

        print("Kaynak dosya oluşturuldu.")

        print("\n3. OTOMATİK TAŞIMA BEKLENİYOR")

        timeout = time.time() + 20

        while time.time() < timeout:
            if expected_new_file.exists() and not incoming_file.exists():
                break

            time.sleep(0.5)

        print("\n4. TEST SONUÇLARI")

        old_file_safe = (
            original_file.exists()
            and original_file.read_text(encoding="utf-8") == "ESKI DOSYA"
        )

        new_file_moved = (
            expected_new_file.exists()
            and expected_new_file.read_text(encoding="utf-8") == "YENI DOSYA"
        )

        source_removed = not incoming_file.exists()

        print("Eski dosya korundu:", old_file_safe)
        print("Yeni dosya farklı isimle taşındı:", new_file_moved)
        print("Kaynak dosya taşındı:", source_removed)

        if old_file_safe and new_file_moved and source_removed:
            print("\nTEST BAŞARILI!")
        else:
            print("\nTEST BAŞARISIZ!")

        print("\n5. ENGINE STATUS")
        print(send_command(client, "status"))

        print("\n6. SERVER STOP")
        print(send_command(client, "stop"))

    finally:
        if client is not None:
            client.close()

        server_process.join(timeout=10)

        if server_process.is_alive():
            server_process.terminate()
            server_process.join()


if __name__ == "__main__":
    test_engine_collision()
