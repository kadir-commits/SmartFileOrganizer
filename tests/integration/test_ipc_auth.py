import unittest

from core.ipc_auth import load_or_create_ipc_key
import subprocess
import sys
import tempfile
import textwrap
from unittest.mock import patch

from pathlib import Path

class TestIPCAuth(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self.temp_dir.name)

        self.key_path_patch = patch(
            "core.ipc_auth.IPC_KEY_PATH",
            temp_path / "ipc.key"
        )
        self.lock_path_patch = patch(
            "core.ipc_auth.IPC_LOCK_PATH",
            temp_path / "ipc.lock"
        )

        self.key_path_patch.start()
        self.lock_path_patch.start()

        self.addCleanup(self.lock_path_patch.stop)
        self.addCleanup(self.key_path_patch.stop)
        self.addCleanup(self.temp_dir.cleanup)

    def test_ipc_key_is_consistent(self):

        key1 = load_or_create_ipc_key()
        key2 = load_or_create_ipc_key()

        self.assertEqual(len(key1), 32)
        self.assertEqual(key1, key2)

    def test_ipc_key_concurrent_access(self):

        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=8) as executor:
            keys = list(
                executor.map(
                    lambda _: load_or_create_ipc_key(),
                    range(20)
                )
            )

        self.assertTrue(
            all(key == keys[0] for key in keys)
        )

    def test_ipc_key_multiple_processes(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            temp_path = Path(temp_dir)

            key_path = temp_path / "ipc.key"
            lock_path = temp_path / "ipc.lock"

            script = textwrap.dedent("""
                import sys
                from pathlib import Path
                import core.ipc_auth as auth

                auth.IPC_KEY_PATH = Path(sys.argv[1])
                auth.IPC_LOCK_PATH = Path(sys.argv[2])

                key = auth.load_or_create_ipc_key()

                print(key.hex())
            """)

            processes = []

            for _ in range(4):
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        script,
                        str(key_path),
                        str(lock_path)
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )

                processes.append(process)

            results = []

            for process in processes:
                stdout, stderr = process.communicate(timeout=30)

                self.assertEqual(
                    process.returncode,
                    0,
                    msg=stderr
                )

                results.append(stdout.strip())

            self.assertEqual(len(set(results)), 1)
            self.assertEqual(len(results[0]), 64)


if __name__ == "__main__":
    unittest.main()