
from multiprocessing import Process
import time

from core.ipc import IPCServer, IPCClient


def server_process():

    server = IPCServer()
    connection = None

    try:
        server.start()

        print("Server başlatıldı.")
        print("Server bağlantı bekliyor...")

        connection = server.accept_connection()

        print("Client bağlandı.")

        message = connection.receive()
        print("Gelen mesaj:", message)

        connection.send({
            "status": "success",
            "message": "Server mesajı aldı."
        })

        print("Server yanıtı gönderildi.")

    except Exception as error:
        print("Server hatası:", error)
        raise

    finally:

        if connection is not None:
            connection.close()

        server.close()
        print("Server kapatıldı.")


def client_process():

    client = IPCClient()

    try:

        # Server bağlantısının hazır olmasını bekle.
        connected = False

        for attempt in range(30):

            try:
                client.connect()
                connected = True
                break

            except (OSError, ConnectionError):
                time.sleep(0.2)

        if not connected:
            raise RuntimeError("Server bağlantısı kurulamadı.")

        print("Client bağlandı.")

        client.send({
            "command": "status",
            "source": "test"
        })

        print("Client mesaj gönderdi.")

        response = client.receive()

        print("Server yanıtı:", response)

        if (
            response.get("status") == "success"
            and response.get("message") == "Server mesajı aldı."
        ):
            print("CLIENT TEST BAŞARILI!")

        else:
            raise RuntimeError("Server yanıtı beklenen formatta değil.")

    except Exception as error:
        print("Client hatası:", error)
        raise

    finally:
        client.close()
        print("Client kapatıldı.")


if __name__ == "__main__":

    server = Process(target=server_process)

    client = Process(target=client_process)

    try:

        print("1. SERVER BAŞLATILIYOR...")

        server.start()

        # Server'ın başlatılması için kısa süre tanı.
        time.sleep(0.5)

        print("\n2. CLIENT BAŞLATILIYOR...")

        client.start()

        # Süreçlerin tamamlanmasını bekle.
        client.join(timeout=15)
        server.join(timeout=15)

        # Takılı kalan süreçleri kontrol et.
        if client.is_alive():
            print("Client zaman aşımına uğradı.")
            client.terminate()
            client.join()

        if server.is_alive():
            print("Server zaman aşımına uğradı.")
            server.terminate()
            server.join()

        print("\n3. TEST SONUCU")

        if client.exitcode == 0 and server.exitcode == 0:
            print("IPC TEST BAŞARILI!")
        else:
            print("IPC TEST BAŞARISIZ!")
            print("Client exit code:", client.exitcode)
            print("Server exit code:", server.exitcode)

    finally:

        if client.is_alive():
            client.terminate()
            client.join()

        if server.is_alive():
            server.terminate()
            server.join()

        print("\nIPC testi tamamlandı.")
