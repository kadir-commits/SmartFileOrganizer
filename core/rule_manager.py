
import copy
import json
import os
import tempfile
import uuid

from pathlib import Path
from threading import RLock


RULES_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "rules.json"
)


class RuleManager:

    def __init__(self, rules_path: Path | None = None):

        self.rules_path = Path(rules_path or RULES_PATH)
        self._lock = RLock()
        self._rules = []

        self.load_rules()

    # --------------------------------------------------
    # LOAD
    # --------------------------------------------------

    def load_rules(self):

        with self._lock:

            if not self.rules_path.exists():
                self._save_rules([])
                self._rules = []
                return

            with self.rules_path.open("r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError("Invalid rules file structure.")

            rules = data.get("rules")

            if not isinstance(rules, list):
                raise ValueError("Rules must be a list.")

            validated = [
                self._validate_rule(rule)
                for rule in rules
            ]

            self._validate_collection(validated)

            self._rules = sorted(
                validated,
                key=lambda rule: rule["priority"]
            )

    # --------------------------------------------------
    # GET
    # --------------------------------------------------

    def get_rules(self):

        with self._lock:
            return copy.deepcopy(self._rules)

    # --------------------------------------------------
    # ADD
    # --------------------------------------------------

    def add_rule(
        self,
        keywords: list[str],
        name: str | None = None,
        target_folder: str | None = None,
        enabled: bool = True
    ):

        with self._lock:

            if name is None or not name.strip():
                name = self._generate_name()

            rule = {
                "id": str(uuid.uuid4()),
                "name": name,
                "keywords": keywords,
                "target_folder": target_folder,
                "priority": len(self._rules) + 1,
                "enabled": enabled
            }

            candidate = self._rules + [rule]

            self._commit(candidate)

            return copy.deepcopy(rule)

    # --------------------------------------------------
    # UPDATE
    # --------------------------------------------------

    def update_rule(self, rule_id: str, **changes):

        allowed_fields = {
            "name",
            "keywords",
            "target_folder",
            "enabled"
        }

        if not changes:
            raise ValueError("No changes provided.")

        if not set(changes).issubset(allowed_fields):
            raise ValueError("Unsupported rule field.")

        with self._lock:

            candidate = copy.deepcopy(self._rules)

            for rule in candidate:

                if rule["id"] == rule_id:

                    rule.update(changes)

                    self._commit(candidate)

                    return copy.deepcopy(rule)

            raise ValueError("Rule not found.")

    # --------------------------------------------------
    # DELETE
    # --------------------------------------------------

    def delete_rule(self, rule_id: str):

        with self._lock:

            deleted_rule = next(
                (
                    rule.copy()
                    for rule in self._rules
                    if rule["id"] == rule_id
                ),
                None
            )

            if deleted_rule is None:
                raise ValueError("Rule not found.")

            candidate = [
                rule.copy()
                for rule in self._rules
                if rule["id"] != rule_id
            ]

            for index, rule in enumerate(candidate, start=1):
                rule["priority"] = index

            self._commit(candidate)

            return deleted_rule
    # --------------------------------------------------
    # MOVE PRIORITY
    # --------------------------------------------------

    def move_rule(self, rule_id: str, new_priority: int):

        if isinstance(new_priority, bool) or not isinstance(new_priority, int):
            raise TypeError("Priority must be an integer.")

        with self._lock:

            candidate = copy.deepcopy(self._rules)

            if not 1 <= new_priority <= len(candidate):
                raise ValueError("Invalid priority.")

            selected = next(
                (rule for rule in candidate if rule["id"] == rule_id),
                None
            )

            if selected is None:
                raise ValueError("Rule not found.")

            candidate.remove(selected)
            candidate.insert(new_priority - 1, selected)

            for index, rule in enumerate(candidate, start=1):
                rule["priority"] = index

            self._commit(candidate)

    # --------------------------------------------------
    # VALIDATION
    # --------------------------------------------------

    @staticmethod
    def _validate_rule(rule):

        if not isinstance(rule, dict):
            raise TypeError("Each rule must be a dictionary.")

        required_fields = {
            "id",
            "name",
            "keywords",
            "target_folder",
            "priority",
            "enabled"
        }

        if not required_fields.issubset(rule):
            raise ValueError("Rule is missing required fields.")

        rule_id = rule["id"]
        name = rule["name"]
        keywords = rule["keywords"]
        target_folder = rule["target_folder"]
        priority = rule["priority"]
        enabled = rule["enabled"]

        if not isinstance(rule_id, str) or not rule_id.strip():
            raise ValueError("Invalid rule ID.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Invalid rule name.")

        if not isinstance(keywords, list) or not keywords:
            raise ValueError("A rule must contain keywords.")

        normalized_keywords = []

        for keyword in keywords:

            if not isinstance(keyword, str):
                raise TypeError("Keywords must be strings.")

            keyword = keyword.strip()

            if not keyword:
                raise ValueError("Keywords cannot be empty.")

            if keyword.casefold() in [
                item.casefold() for item in normalized_keywords
            ]:
                raise ValueError("Duplicate keyword.")

            normalized_keywords.append(keyword)

        if target_folder is not None:

            if not isinstance(target_folder, str):
                raise TypeError("Target folder must be a string or None.")

            target_folder = target_folder.strip() or None

        if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
            raise ValueError("Invalid priority.")

        if not isinstance(enabled, bool):
            raise TypeError("Enabled must be a boolean.")

        return {
            "id": rule_id,
            "name": name.strip(),
            "keywords": normalized_keywords,
            "target_folder": target_folder,
            "priority": priority,
            "enabled": enabled
        }

    @staticmethod
    def _validate_collection(rules):

        ids = [rule["id"] for rule in rules]
        priorities = [rule["priority"] for rule in rules]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate rule ID.")

        if len(priorities) != len(set(priorities)):
            raise ValueError("Duplicate rule priority.")

    # --------------------------------------------------
    # INTERNAL HELPERS
    # --------------------------------------------------

    def _generate_name(self):

        existing_names = {
            rule["name"].casefold()
            for rule in self._rules
        }

        number = 1

        while f"kural {number}".casefold() in existing_names:
            number += 1

        return f"Kural {number}"

    def _commit(self, candidate):

        validated = [
            self._validate_rule(rule)
            for rule in candidate
        ]

        self._validate_collection(validated)

        validated.sort(key=lambda rule: rule["priority"])

        self._save_rules(validated)

        # Bellek ancak kayıt başarılı olursa güncellenir.
        self._rules = validated

    def _save_rules(self, rules):

        self.rules_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        data = {"rules": rules}

        temp_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.rules_path.parent,
                suffix=".tmp",
                delete=False
            ) as file:

                temp_path = Path(file.name)

                json.dump(
                    data,
                    file,
                    ensure_ascii=False,
                    indent=4
                )

                file.flush()
                os.fsync(file.fileno())

            os.replace(temp_path, self.rules_path)

        finally:

            if temp_path is not None and temp_path.exists():
                temp_path.unlink()