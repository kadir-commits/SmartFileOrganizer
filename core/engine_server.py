from core.config_manager import load_config, save_config
from core.history_manager import read_history_records
from core.engine import OrganizerEngine
from core.ipc import IPCServer
from core.process_lock import ProcessLock
from core.paths import APP_DATA_DIR


class EngineServer:

    def __init__(self, source_folder=None):

        self.engine = OrganizerEngine(
            source_folder=source_folder
        )
        self.ipc_server = IPCServer()
        self.process_lock = ProcessLock(
            APP_DATA_DIR / "server.lock"
        )

        self._running = False
        self._connection = None

    def start(self):

        if self._running:
            raise RuntimeError("EngineServer is already running.")

        if not self.process_lock.acquire():
            raise RuntimeError("EngineServer is already running.")

        try:
            self.ipc_server.start()
            self.engine.start()

        except Exception:
            self.ipc_server.close()
            self.process_lock.release()
            raise

        self._running = True

        print("EngineServer started.")
        print("OrganizerEngine started.")
        print("Client bağlantısı bekleniyor...")

    def handle_command(self, message: dict) -> dict:

        if not isinstance(message, dict):
            return {
                "status": "error",
                "message": "Invalid message format."
            }

        command = message.get("command")

        if not isinstance(command, str) or not command.strip():
            return {
                "status": "error",
                "message": "Invalid command."
            }

        command = command.strip().lower()

        if command == "status":

            return {
                "status": "success",
                "data": self.engine.get_status()
            }

        elif command == "set_source_folder":

            from pathlib import Path

            source_folder = message.get("source_folder")

            if not isinstance(source_folder, str) or not source_folder.strip():
                return {
                    "status": "error",
                    "message": "Invalid source folder."
                }

            folder = Path(source_folder).expanduser()

            if not folder.is_dir():
                return {
                    "status": "error",
                    "message": "Selected folder does not exist."
                }

            if self.engine._state != "created":
                return {
                    "status": "error",
                    "message": "Folder can only be changed before engine startup."
                }

            config = load_config()
            config["source_folder"] = str(folder.resolve())
            save_config(config)

            self.engine = OrganizerEngine(
                source_folder=folder
            )

            return {
                "status": "success",
                "message": "Source folder updated.",
                "data": {
                    "source_folder": str(folder.resolve())
                }
            }


        elif command == "start":

            if self.engine._state == "running":
                return {

                    "status": "success",

                    "message": "Engine is already running."

                }

            if self.engine._state != "created":
                return {

                    "status": "error",

                    "message": "Engine cannot be started in its current state."

                }

            self.engine.start()

            return {

                "status": "success",

                "message": "Engine started."

            }

        elif command == "pause":

            self.engine.pause()

            return {
                "status": "success",
                "message": "Engine paused."
            }

        elif command == "resume":

            self.engine.resume()

            return {
                "status": "success",
                "message": "Engine resumed."
            }

        elif command == "scan":

            result = self.engine.run_scan()

            return {
                "status": "success",
                "data": result
            }


        elif command == "get_rules":

            rules = self.engine.rule_manager.get_rules()

            return {
                "status": "success",
                "data": {
                    "rules": rules
                }
            }

        elif command == "add_rule":

            name = message.get("name")
            keywords = message.get("keywords")
            target_folder = message.get("target_folder", "")

            try:
                rule = self.engine.rule_manager.add_rule(
                    name=name,
                    keywords=keywords,
                    target_folder=target_folder
                )

            except (ValueError, TypeError) as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "message": "Rule added.",
                "data": rule
            }


        elif command == "delete_rule":

            rule_id = message.get("rule_id")

            if not isinstance(rule_id, str) or not rule_id.strip():
                return {
                    "status": "error",
                    "message": "Invalid rule_id."
                }

            try:
                deleted_rule = self.engine.rule_manager.delete_rule(rule_id)

            except (ValueError, TypeError) as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "message": "Rule deleted.",
                "data": deleted_rule
            }


        elif command == "update_rule":

            rule_id = message.get("rule_id")
            changes = message.get("changes")

            if not isinstance(rule_id, str) or not rule_id.strip():
                return {
                    "status": "error",
                    "message": "Invalid rule ID."
                }

            if not isinstance(changes, dict):
                return {
                    "status": "error",
                    "message": "Invalid rule changes."
                }

            try:
                updated_rule = self.engine.rule_manager.update_rule(
                    rule_id,
                    **changes
                )

            except (ValueError, TypeError) as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "message": "Rule updated.",
                "data": updated_rule
            }


        elif command == "history":
            limit = message.get("limit", 100)

            if (
                    not isinstance(limit, int)
                    or isinstance(limit, bool)
                    or limit < 1
            ):
                return {
                    "status": "error",
                    "message": "Invalid history limit."
                }

            try:
                source_folder = message.get("source_folder")

                if source_folder is not None and (
                        not isinstance(source_folder, str)
                        or not source_folder.strip()
                ):
                    return {
                        "status": "error",
                        "message": "Invalid source folder."
                    }

                records = read_history_records(
                    self.engine.history_path,
                    limit=limit,
                    source_folder=source_folder
                )

            except (OSError, ValueError) as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "data": {
                    "records": records,
                    "count": len(records)
                }
            }


        elif command == "stop":

            source_folder = self.engine.source_folder

            history_path = self.engine.history_path

            # Mevcut motoru güvenli şekilde durdur.

            self.engine.stop()

            # Aynı ayarlarla yeni ve başlatılabilir motor oluştur.

            self.engine = OrganizerEngine(

                source_folder=source_folder,

                history_path=history_path

            )

            return {

                "status": "success",

                "message": "Engine stopped. Server is still running."

            }

        return {
            "status": "error",
            "message": f"Unknown command: {command}"
        }

    def serve(self) -> None:

        if not self._running:
            raise RuntimeError("EngineServer is not running.")

        while self._running:

            try:
                print("Client bağlantısı bekleniyor...")

                self._connection = self.ipc_server.accept_connection()

                print("Client bağlandı.")

                while self._running:

                    try:
                        message = self._connection.receive()

                    except (EOFError, OSError):
                        print("Client bağlantısı kesildi.")
                        break

                    response = self.handle_command(message)

                    try:
                        self._connection.send(response)

                    except (EOFError, OSError):
                        print("Client'a yanıt gönderilemedi.")
                        break

                    if response.get("shutdown"):
                        print("Client bağlantısının kapanması bekleniyor...")

                        try:
                            self._connection.receive()
                        except (EOFError, OSError):
                            pass

                        self.stop()
                        break

            except (EOFError, OSError) as error:
                if self._running:
                    print("Bağlantı hatası:", error)

            finally:
                if self._connection is not None:
                    self._connection.close()
                    self._connection = None

    def stop(self) -> None:

        if not self._running:
            return

        self._running = False

        try:
            self.ipc_server.close()
            self.engine.stop()

        finally:
            self.process_lock.release()

        print("EngineServer stopped.")

def main():

    server = EngineServer()

    try:
        server.start()
        server.serve()

    except KeyboardInterrupt:
        print("EngineServer kapatılıyor...")

    finally:
        server.stop()


if __name__ == "__main__":
    main()
