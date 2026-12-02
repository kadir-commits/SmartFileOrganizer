
import json
from core.ipc_auth import load_or_create_ipc_key

from multiprocessing.connection import (
    Connection,
    Listener,
    Client
)


PIPE_ADDRESS = r"\\.\pipe\SmartFileOrganizer"
MAX_MESSAGE_SIZE = 1_000_000


class IPC:

    def __init__(self, connection: Connection):
        self.connection = connection

    def send(self, message: dict) -> None:

        if not isinstance(message, dict):
            raise TypeError("Message must be a dictionary.")

        encoded_message = json.dumps(
            message,
            ensure_ascii=False
        ).encode("utf-8")

        self.connection.send_bytes(encoded_message)

    def receive(self) -> dict:

        received_data = self.connection.recv_bytes(
            maxlength=MAX_MESSAGE_SIZE
        )

        message = json.loads(
            received_data.decode("utf-8")
        )

        if not isinstance(message, dict):
            raise ValueError(
                "Received message must be a dictionary."
            )

        return message

    def close(self) -> None:
        self.connection.close()


class IPCServer:

    def __init__(self):
        self.listener = None

    def start(self) -> None:

        if self.listener is not None:
            raise RuntimeError("IPC server is already running.")

        self.listener = Listener(
            address=PIPE_ADDRESS,
            family="AF_PIPE",
            authkey=load_or_create_ipc_key()
        )

    def accept_connection(self) -> IPC:

        if self.listener is None:
            raise RuntimeError("IPC server is not started.")

        connection = self.listener.accept()

        return IPC(connection)

    def close(self) -> None:

        if self.listener is not None:
            self.listener.close()
            self.listener = None


class IPCClient:

    def __init__(self):
        self.ipc = None

    def connect(self) -> None:

        if self.ipc is not None:
            raise RuntimeError("IPC client is already connected.")

        connection = Client(
            address=PIPE_ADDRESS,
            family="AF_PIPE",
            authkey=load_or_create_ipc_key()
        )

        self.ipc = IPC(connection)

    def send(self, message: dict) -> None:

        if self.ipc is None:
            raise RuntimeError("IPC client is not connected.")

        self.ipc.send(message)

    def receive(self) -> dict:

        if self.ipc is None:
            raise RuntimeError("IPC client is not connected.")

        return self.ipc.receive()

    def close(self) -> None:

        if self.ipc is not None:
            self.ipc.close()
            self.ipc = None
