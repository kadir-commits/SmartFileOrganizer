import msvcrt
from pathlib import Path


class ProcessLock:

    def __init__(self, lock_path: Path):
        self.lock_path = Path(lock_path)
        self._file = None
        self._locked = False

    def acquire(self) -> bool:

        if self._locked:
            return True

        self.lock_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self._file = self.lock_path.open("a+b")

        try:
            self._file.seek(0)

            if self._file.read(1) == b"":
                self._file.seek(0)
                self._file.write(b"\0")
                self._file.flush()

            self._file.seek(0)

            msvcrt.locking(
                self._file.fileno(),
                msvcrt.LK_NBLCK,
                1
            )

            self._locked = True
            return True

        except OSError:
            self._file.close()
            self._file = None
            return False

    def release(self) -> None:

        if not self._locked or self._file is None:
            return

        try:
            self._file.seek(0)

            msvcrt.locking(
                self._file.fileno(),
                msvcrt.LK_UNLCK,
                1
            )

        finally:
            self._file.close()
            self._file = None
            self._locked = False

    def __enter__(self):
        if not self.acquire():
            raise RuntimeError("Engine is already running.")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.release()
