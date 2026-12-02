
import subprocess
import sys
import time

from pathlib import Path

from core.ipc import IPCClient


class EngineLauncher:

    def __init__(self):
        self.process = None

        self.project_root = Path(__file__).resolve().parents[1]

    def is_running(self) -> bool:

        client = IPCClient()

        try:
            client.connect()
            client.close()
            return True

        except (ConnectionError, OSError, EOFError):
            return False

    def start(self) -> bool:

        # Sunucu zaten çalışıyorsa yeni süreç oluşturma.
        if self.is_running():
            return True

        # EngineServer'ı ayrı bir Python sürecinde başlat.
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "core.engine_server"
            ],
            cwd=self.project_root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        # IPC bağlantısının hazır olmasını bekle.
        timeout = 15
        start_time = time.monotonic()

        while time.monotonic() - start_time < timeout:

            if self.process.poll() is not None:
                return False

            if self.is_running():
                return True

            time.sleep(0.25)

        return False
