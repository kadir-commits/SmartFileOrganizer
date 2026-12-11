from core.config_manager import load_config, save_config
from core.history_manager import (
    read_history_records,
    read_operations
)
from core.engine import OrganizerEngine
from core.ipc import IPCServer
from core.process_lock import ProcessLock
from core.paths import APP_DATA_DIR
from core.rule_manager import RuleManager


class EngineServer:

    def __init__(self, source_folder=None):

        self.engine = None
        self.rule_manager = RuleManager()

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

        except Exception:
            self.ipc_server.close()
            self.process_lock.release()
            raise

        self._running = True

        print("EngineServer started.")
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

            if self.engine is not None:
                self.clear_invalid_source_folder()

            if self.engine is None:
                return {
                    "status": "success",
                    "data": {
                        "engine_state": "unconfigured",
                        "watcher_running": False,
                        "monitor_running": False,
                        "task_manager": {
                            "pending_tasks": 0,
                            "active_tasks": 0,
                            "completed_tasks": 0,
                            "failed_tasks": 0,
                            "shutdown": False
                        }
                    }
                }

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

            folder = Path(source_folder).expanduser().resolve()

            if not folder.is_dir():
                return {
                    "status": "error",
                    "message": "Selected folder does not exist."
                }

            self.clear_invalid_source_folder()

            # Aynı klasör zaten yapılandırılmışsa yeniden yapılandırma.
            if (
                    self.engine is not None
                    and self.engine.source_folder.resolve() == folder
            ):
                return {
                    "status": "success",
                    "message": "Source folder is already configured.",
                    "data": {
                        "source_folder": str(folder)
                    }
                }

            # Farklı klasöre geçişte mevcut motor durumunu kontrol et.
            if (
                    self.engine is not None
                    and self.engine._state != "created"
            ):
                return {
                    "status": "error",
                    "message": "Folder can only be changed before engine startup."
                }

            try:
                new_engine = OrganizerEngine(
                    source_folder=folder,
                    rule_manager=self.rule_manager
                )

                config = load_config()
                config["source_folder"] = str(folder)
                save_config(config)

                self.engine = new_engine

            except Exception as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "message": "Source folder updated.",
                "data": {
                    "source_folder": str(folder)
                }
            }

        elif command == "start":

            if self.engine is None:
                return {
                    "status": "error",
                    "message": "Please select a source folder first."
                }

            if self.clear_invalid_source_folder():
                return {
                    "status": "error",
                    "message": "Source folder no longer exists. Please select another folder."
                }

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

            try:
                self.engine.start()

            except Exception as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "message": "Engine started."
            }

        elif command == "pause":

            if self.engine is None:
                return {
                    "status": "error",
                    "message": "Engine is not configured."
                }

            if self.clear_invalid_source_folder():
                return {
                    "status": "error",
                    "message": "Source folder no longer exists. Please select another folder."
                }

            if self.engine._state != "running":
                return {
                    "status": "error",
                    "message": "Engine is not running."
                }

            self.engine.pause()

            return {
                "status": "success",
                "message": "Engine paused."
            }

        elif command == "resume":

            if self.engine is None:
                return {
                    "status": "error",
                    "message": "Engine is not configured."
                }

            if self.clear_invalid_source_folder():
                return {
                    "status": "error",
                    "message": "Source folder no longer exists. Please select another folder."
                }

            if self.engine._state != "paused":
                return {
                    "status": "error",
                    "message": "Engine is not paused."
                }

            self.engine.resume()

            return {
                "status": "success",
                "message": "Engine resumed."
            }

        elif command == "scan":

            if self.engine is None:
                return {
                    "status": "error",
                    "message": "Engine is not configured."
                }

            if self.clear_invalid_source_folder():
                return {
                    "status": "error",
                    "message": "Source folder no longer exists. Please select another folder."
                }

            if self.engine._state not in {"running", "paused"}:
                return {
                    "status": "error",
                    "message": "Engine is not running."
                }

            try:
                result = self.engine.run_scan()

            except Exception as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            return {
                "status": "success",
                "data": result
            }

        elif command == "get_rules":

            rules = self.rule_manager.get_rules()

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
                rule = self.rule_manager.add_rule(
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
                deleted_rule = self.rule_manager.delete_rule(rule_id)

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
                updated_rule = self.rule_manager.update_rule(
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

        elif command == "rollback":

            if self.engine is None:
                return {
                    "status": "error",
                    "message": "Engine is not configured."
                }

            if self.clear_invalid_source_folder():
                return {
                    "status": "error",
                    "message": "Source folder no longer exists."
                }

            operation_id = message.get("operation_id")

            if not isinstance(operation_id, str) or not operation_id.strip():
                return {
                    "status": "error",
                    "message": "Invalid operation ID."
                }

            try:
                result = self.engine.rollback(operation_id)

            except (ValueError, RuntimeError, OSError) as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            except Exception as error:
                return {
                    "status": "error",
                    "message": f"Rollback failed: {error}"
                }

            return {
                "status": "success",
                "data": result
            }

        elif command == "operations":

            limit = message.get("limit", 100)

            if (
                not isinstance(limit, int)
                or isinstance(limit, bool)
                or limit < 1
            ):
                return {
                    "status": "error",
                    "message": "Invalid operations limit."
                }

            source_folder = message.get("source_folder")

            if source_folder is not None and (
                not isinstance(source_folder, str)
                or not source_folder.strip()
            ):
                return {
                    "status": "error",
                    "message": "Invalid source folder."
                }

            try:
                from pathlib import Path

                history_path = (
                    Path(__file__).resolve().parents[1]
                    / "data"
                    / "history.jsonl"
                )

                operations = read_operations(
                    history_path,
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
                    "operations": operations,
                    "count": len(operations)
                }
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

            source_folder = message.get("source_folder")

            if source_folder is not None and (

                    not isinstance(source_folder, str)

                    or not source_folder.strip()

            ):
                return {

                    "status": "error",

                    "message": "Invalid source folder."

                }

            try:
                from pathlib import Path
                history_path = (

                        Path(__file__).resolve().parents[1]

                        / "data"

                        / "history.jsonl"

                )

                records = read_history_records(

                    history_path,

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

            if self.engine is None:
                return {
                    "status": "success",
                    "message": "Engine is not configured."
                }

            source_folder = self.engine.source_folder
            history_path = self.engine.history_path

            try:
                self.engine.stop()

            except Exception as error:
                return {
                    "status": "error",
                    "message": str(error)
                }

            if source_folder.is_dir():

                try:
                    self.engine = OrganizerEngine(
                        source_folder=source_folder,
                        history_path=history_path,
                        rule_manager=self.rule_manager
                    )

                except Exception as error:
                    self.engine = None
                    return {
                        "status": "error",
                        "message": str(error)
                    }

            else:
                config = load_config()
                config["source_folder"] = ""
                save_config(config)
                self.engine = None

            return {
                "status": "success",
                "message": "Engine stopped. Server is still running."
            }

        return {
            "status": "error",
            "message": "Unknown command."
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
            if self.engine is not None:
                self.engine.stop()
                self.engine = None

        finally:
            self.process_lock.release()

        print("EngineServer stopped.")

    def clear_invalid_source_folder(self):

        if self.engine is None:
            return False

        if self.engine.source_folder.is_dir():
            return False

        try:
            self.engine.stop()
        except Exception:
            pass

        config = load_config()
        config["source_folder"] = ""
        save_config(config)

        self.engine = None

        return True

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
