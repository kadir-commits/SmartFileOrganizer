import secrets
import msvcrt
from core.paths import IPC_KEY_PATH

IPC_LOCK_PATH = IPC_KEY_PATH.with_suffix(".lock")


def load_or_create_ipc_key() -> bytes:

    with IPC_LOCK_PATH.open("a+b") as lock_file:

        lock_file.seek(0)

        msvcrt.locking(
            lock_file.fileno(),
            msvcrt.LK_LOCK,
            1
        )

        try:
            # Kilit alındıktan sonra dosyayı kontrol et.
            lock_file.seek(0, 2)

            if lock_file.tell() == 0:
                lock_file.write(b"\0")
                lock_file.flush()

            if IPC_KEY_PATH.exists():

                key = IPC_KEY_PATH.read_bytes()

                if len(key) != 32:
                    raise ValueError(
                        "IPC authentication key is invalid."
                    )

                return key

            key = secrets.token_bytes(32)

            IPC_KEY_PATH.write_bytes(key)

            return key

        finally:
            lock_file.seek(0)

            msvcrt.locking(
                lock_file.fileno(),
                msvcrt.LK_UNLCK,
                1
            )