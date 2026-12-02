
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


def test_engine_server():

    user_path = input("Test klasörünün yolunu gir: ").strip().strip('"')
    base_folder = Path(user_path).resolve()

    if not base_folder.is_dir():
        print("Geçersiz klasör.")
        return

    source_folder = base_folder / f"engine_server_test_{uuid.uuid4().hex[:8]}"
    source_folder.mkdir()

    server_process = Process(
        target=run_server,
        args=(source_folder,)
    )

    first_client = None
    second_client = None

    try:
        # 1. SERVER BAŞLAT
        print("\n1. ENGINE SERVER BAŞLATILIYOR...")

        server_process.start()

        # 2. İLK CLIENT BAĞLANTISI
        first_client = connect_client()

        print("\n2. İLK CLIENT STATUS TESTİ")

        response = send_command(first_client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: İlk status isteği başarısız.")
            return

        print("TEST BAŞARILI: İlk client status aldı.")

        # 3. İLK CLIENT KAPAT
        print("\n3. İLK CLIENT KAPATILIYOR...")

        first_client.close()
        first_client = None

        time.sleep(1)

        if server_process.is_alive():
            print("TEST BAŞARILI: İlk client kapandı, EngineServer çalışıyor.")
        else:
            print("TEST BAŞARISIZ: EngineServer beklenmedik şekilde durdu.")
            return

        # 4. İKİNCİ CLIENT BAĞLANTISI
        print("\n4. İKİNCİ CLIENT BAĞLANTISI")

        second_client = connect_client()
        print("TEST BAŞARILI: İkinci client bağlandı.")

        # 5. İKİNCİ CLIENT STATUS
        print("\n5. İKİNCİ CLIENT STATUS TESTİ")

        response = send_command(second_client, "status")
        print(response)

        if response.get("status") != "success":
            print("TEST BAŞARISIZ: İkinci status isteği başarısız.")
            return

        print("TEST BAŞARILI: İkinci client status aldı.")

        # 6. GEÇERSİZ KOMUT
        print("\n6. GEÇERSİZ KOMUT TESTİ")

        response = send_command(second_client, "delete_everything")
        print(response)

        if response.get("status") == "error":
            print("TEST BAŞARILI: Geçersiz komut reddedildi.")
        else:
            print("TEST BAŞARISIZ: Geçersiz komut beklenen şekilde reddedilmedi.")

        # 7. BOŞ KOMUT
        print("\n7. BOŞ KOMUT TESTİ")

        second_client.send({})
        response = second_client.receive()

        print(response)

        if response.get("status") == "error":
            print("TEST BAŞARILI: Boş komut reddedildi.")
        else:
            print("TEST BAŞARISIZ: Boş komut beklenen şekilde reddedilmedi.")

        # 8. SERVER ÇALIŞMAYA DEVAM EDİYOR MU?
        print("\n8. SON STATUS TESTİ")

        response = send_command(second_client, "status")
        print(response)

        if response.get("status") == "success":
            print("TEST BAŞARILI: Server hatalı isteklerden sonra çalışıyor.")
        else:
            print("TEST BAŞARISIZ: Server status isteğine cevap veremedi.")
            return

        # 9. SERVER STOP
        print("\n9. SERVER STOP TESTİ")

        response = send_command(second_client, "stop")
        print(response)

        if response.get("status") == "success":
            print("TEST BAŞARILI: Stop komutu kabul edildi.")
        else:
            print("TEST BAŞARISIZ: Stop komutu başarısız.")

        second_client.close()
        second_client = None

    finally:

        if first_client is not None:
            first_client.close()

        if second_client is not None:
            second_client.close()

        server_process.join(timeout=10)

        if server_process.is_alive():
            print("Server zamanında kapanmadı, zorla sonlandırılıyor.")
            server_process.terminate()
            server_process.join()

        print("\nTest tamamlandı.")
        print("Test klasörü:", source_folder)


if __name__ == "__main__":
    test_engine_server()
