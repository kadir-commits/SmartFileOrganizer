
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


def create_test_folder(prefix):

    base_path = Path(
        input("Test klasörünün yolunu gir: ").strip().strip('"')
    ).resolve()

    if not base_path.is_dir():
        raise ValueError("Geçersiz klasör.")

    source_folder = base_path / f"{prefix}_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    return source_folder


def stop_server(client, server_process):

    if client is not None:

        try:
            response = send_command(client, "stop")
            print("Server stop:", response)

        except (OSError, ConnectionError, RuntimeError) as error:
            print("Server stop isteği gönderilemedi:", error)

        finally:
            client.close()

    server_process.join(timeout=15)

    if server_process.is_alive():

        print("Server kapanmadı, zorla sonlandırılıyor.")

        server_process.terminate()
        server_process.join()

    print("Server process kapatıldı.")


def test_startup_scan():

    source_folder = create_test_folder("startup_test")

    # Engine başlamadan önce dosyaları oluştur.
    filenames = [
        "startup_document.txt",
        "startup_image.png",
        "startup_archive.zip"
    ]

    for filename in filenames:

        (source_folder / filename).write_bytes(
            b"SmartFile Organizer startup test."
        )

    print("\nBaşlangıç dosyaları oluşturuldu.")

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    try:

        # 1. ENGINE SERVER BAŞLAT
        print("\n1. ENGINE SERVER BAŞLATILIYOR...")

        server_process.start()
        client = connect_client()

        print("Client bağlandı.")

        # 2. BEKLENEN HEDEF DOSYALAR
        print("\n2. STARTUP SCAN TESTİ")

        expected_destinations = [
            source_folder / "documents" / "startup_document.txt",
            source_folder / "images" / "startup_image.png",
            source_folder / "archives" / "startup_archive.zip"
        ]

        timeout = time.monotonic() + 30

        while time.monotonic() < timeout:

            if all(path.is_file() for path in expected_destinations):
                break

            time.sleep(0.25)

        else:

            print("\nSTARTUP SCAN TEST BAŞARISIZ!")

            for path in expected_destinations:
                print(path.name, ":", path.is_file())

            return

        print("\nTüm dosyalar doğru klasörlere taşındı.")

        for path in expected_destinations:
            print("Taşındı:", path)

        # 3. ENGINE STATUS
        print("\n3. ENGINE STATUS TESTİ")

        response = send_command(client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Status alınamadı.")
            return

        task_status = response["data"]["task_manager"]

        # 4. SONUÇ KONTROLÜ
        print("\n4. STARTUP SCAN SONUÇ KONTROLÜ")

        if (
            all(path.is_file() for path in expected_destinations)
            and task_status["completed_tasks"] == 3
            and task_status["failed_tasks"] == 0
            and task_status["pending_tasks"] == 0
            and task_status["active_tasks"] == 0
        ):

            print("\nSTARTUP SCAN TEST BAŞARILI!")

        else:

            print("\nSTARTUP SCAN TEST BAŞARISIZ!")
            print("Görev durumu:", task_status)

    finally:

        stop_server(client, server_process)

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


def test_startup_scan_duplicate_detection():

    source_folder = create_test_folder("duplicate_test")

    filename = f"duplicate_test_{uuid.uuid4().hex[:8]}.txt"
    test_file = source_folder / filename

    # Dosya Engine başlamadan önce oluşturuluyor.
    test_file.write_text(
        "Duplicate detection test.",
        encoding="utf-8"
    )

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    client = None

    try:

        # 1. ENGINE SERVER BAŞLAT
        print("\n1. ENGINE SERVER BAŞLATILIYOR...")

        server_process.start()
        client = connect_client()

        print("Client bağlandı.")

        # 2. STARTUP SCAN VE WATCHER BEKLENİYOR
        print("\n2. DOSYA TAŞINMASI BEKLENİYOR...")

        destination = source_folder / "documents" / filename

        timeout = time.monotonic() + 20

        while time.monotonic() < timeout:

            if destination.is_file():
                break

            time.sleep(0.2)

        else:

            print("TEST BAŞARISIZ: Dosya taşınamadı!")
            return

        # 3. İŞLEMLERİN TAMAMLANMASINI BEKLE
        print("\n3. GÖREVLERİN TAMAMLANMASI BEKLENİYOR...")

        time.sleep(2)

        # 4. ENGINE STATUS
        print("\n4. ENGINE STATUS")

        response = send_command(client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: Status alınamadı.")
            return

        task_status = response["data"]["task_manager"]

        # 5. DUPLICATE DETECTION KONTROLÜ
        print("\n5. DUPLICATE DETECTION KONTROLÜ")

        if (
            destination.is_file()
            and not test_file.exists()
            and task_status["completed_tasks"] == 1
            and task_status["failed_tasks"] == 0
            and task_status["pending_tasks"] == 0
            and task_status["active_tasks"] == 0
        ):

            print("\nDUPLICATE DETECTION TEST BAŞARILI!")
            print("Dosya yalnızca bir kez işlendi.")

        else:

            print("\nDUPLICATE DETECTION TEST BAŞARISIZ!")
            print("Görev durumu:", task_status)

            print("Kaynak dosya mevcut:", test_file.exists())
            print("Hedef dosya mevcut:", destination.exists())

    finally:

        stop_server(client, server_process)

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":

    print("\n========== STARTUP SCAN TEST ==========")
    test_startup_scan()

    print("\n========== DUPLICATE DETECTION TEST ==========")
    test_startup_scan_duplicate_detection()

    print("\n========== TÜM TESTLER TAMAMLANDI ==========")
