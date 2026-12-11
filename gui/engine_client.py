
from core.ipc import IPCClient


class EngineClient:

    def __init__(self):
        self.client = IPCClient()
        self.connected = False

    def connect(self):
        if self.connected:
            return

        self.client.connect()
        self.connected = True

    def send_command(self, command: str, **parameters) -> dict:

        if not self.connected:
            raise ConnectionError("Engine bağlantısı kurulmamış.")

        message = {
            "command": command,
            **parameters
        }

        try:
            self.client.send(message)
            return self.client.receive()

        except (ConnectionError, OSError, EOFError):
            self.client.close()
            self.connected = False
            raise

    def get_rules(self) -> list[dict]:

        response = self.send_command("get_rules")

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Rules could not be loaded.")
            )

        return response["data"]["rules"]

    def add_rule(self, name: str, keywords: list[str],
                 target_folder: str = "") -> dict:

        response = self.send_command(
            "add_rule",
            name=name,
            keywords=keywords,
            target_folder=target_folder
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Rule could not be added.")
            )

        return response["data"]

    def delete_rule(self, rule_id: str) -> dict:

        response = self.send_command(
            "delete_rule",
            rule_id=rule_id
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Rule could not be deleted.")
            )

        return response["data"]

    def update_rule(self, rule_id: str, changes: dict) -> dict:

        response = self.send_command(
            "update_rule",
            rule_id=rule_id,
            changes=changes
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Rule could not be updated.")
            )

        return response["data"]

    def set_rule_enabled(self, rule_id: str, enabled: bool) -> dict:

        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a boolean.")

        return self.update_rule(
            rule_id,
            {"enabled": enabled}
        )

    def get_history(
            self,
            limit: int = 100,
            source_folder: str | None = None
    ) -> list[dict]:

        response = self.send_command(
            "history",
            limit=limit,
            source_folder=source_folder
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "History could not be loaded.")
            )

        return response["data"]["records"]


    def get_operations(
            self,
            limit: int = 100,
            source_folder: str | None = None
    ) -> list[dict]:

        response = self.send_command(
            "operations",
            limit=limit,
            source_folder=source_folder
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Operations could not be loaded.")
            )

        return response["data"]["operations"]

    def rollback_operation(self, operation_id: str) -> dict:

        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("Invalid operation ID.")

        response = self.send_command(
            "rollback",
            operation_id=operation_id
        )

        if response.get("status") != "success":
            raise RuntimeError(
                response.get("message", "Rollback failed.")
            )

        return response["data"]

    def close(self):

        if self.connected:
            self.client.close()
            self.connected = False
