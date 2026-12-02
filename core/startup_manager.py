
import os

from pathlib import Path


class StartupManager:

    def __init__(self):

        self.project_root = Path(__file__).resolve().parents[1]

        self.pythonw_path = Path(__import__("sys").executable).with_name(
            "pythonw.exe"
        )

        self.runner_path = (
            self.project_root
            / "core"
            / "startup_runner.py"
        )

        self.startup_folder = (
            Path(os.environ["APPDATA"])
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
        )

        self.startup_file = (
            self.startup_folder
            / "SmartFileOrganizer Engine.vbs"
        )

        self.last_error = ""

    def is_enabled(self) -> bool:
        """Başlangıç dosyasının varlığını kontrol eder."""

        return self.startup_file.is_file()

    def enable(self) -> bool:
        """Engine'i Windows kullanıcı başlangıcına ekler."""

        self.last_error = ""

        if self.is_enabled():
            return True

        if not self.pythonw_path.is_file():
            self.last_error = (
                f"pythonw.exe bulunamadı:\n"
                f"{self.pythonw_path}"
            )
            return False

        if not self.runner_path.is_file():
            self.last_error = (
                f"startup_runner.py bulunamadı:\n"
                f"{self.runner_path}"
            )
            return False

        try:

            self.startup_folder.mkdir(
                parents=True,
                exist_ok=True
            )

            command = (
                f'"{self.pythonw_path}" '
                f'"{self.runner_path}"'
            )

            escaped_command = command.replace('"', '""')

            script = (
                'Set shell = CreateObject("WScript.Shell")\n'
                f'shell.Run "{escaped_command}", 0, False\n'
            )

            temp_file = self.startup_file.with_suffix(".tmp")

            temp_file.write_text(
                script,
                encoding="utf-16"
            )

            temp_file.replace(self.startup_file)

            return True

        except OSError as error:

            self.last_error = str(error)
            return False

    def disable(self) -> bool:
        """Otomatik başlatma dosyasını kaldırır."""

        self.last_error = ""

        if not self.is_enabled():
            return True

        try:

            self.startup_file.unlink()

            return True

        except OSError as error:

            self.last_error = str(error)
            return False
