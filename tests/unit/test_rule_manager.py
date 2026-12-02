
import json
import tempfile
import unittest

from pathlib import Path

from core.rule_manager import RuleManager


class TestRuleManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.rules_path = Path(self.temp_dir.name) / "rules.json"

        self.manager = RuleManager(
            rules_path=self.rules_path
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    # -----------------------------------------
    # INITIALIZATION
    # -----------------------------------------

    def test_creates_empty_rules_file(self):

        self.assertTrue(self.rules_path.exists())

        with self.rules_path.open(encoding="utf-8") as file:
            data = json.load(file)

        self.assertEqual(data, {"rules": []})

    def test_initial_rules_are_empty(self):

        self.assertEqual(
            self.manager.get_rules(),
            []
        )

    # -----------------------------------------
    # ADD
    # -----------------------------------------

    def test_add_rule(self):

        rule = self.manager.add_rule(
            name="Programlama",
            keywords=["Python", "Java"]
        )

        self.assertEqual(rule["name"], "Programlama")
        self.assertEqual(rule["keywords"], ["Python", "Java"])
        self.assertEqual(rule["priority"], 1)
        self.assertTrue(rule["enabled"])
        self.assertIsNotNone(rule["id"])

    def test_add_rule_generates_default_name(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        self.assertEqual(rule["name"], "Kural 1")

    def test_default_names_are_unique(self):

        first = self.manager.add_rule(
            keywords=["Python"]
        )

        second = self.manager.add_rule(
            keywords=["Java"]
        )

        self.assertEqual(first["name"], "Kural 1")
        self.assertEqual(second["name"], "Kural 2")

    def test_add_rule_updates_memory_and_file(self):

        self.manager.add_rule(
            name="Belgeler",
            keywords=["PDF"]
        )

        memory_rules = self.manager.get_rules()

        with self.rules_path.open(encoding="utf-8") as file:
            file_rules = json.load(file)["rules"]

        self.assertEqual(memory_rules, file_rules)

    # -----------------------------------------
    # UPDATE
    # -----------------------------------------

    def test_update_rule(self):

        rule = self.manager.add_rule(
            name="Programlama",
            keywords=["Python"]
        )

        updated = self.manager.update_rule(
            rule["id"],
            name="Yazılım",
            keywords=["Python", "Java"]
        )

        self.assertEqual(updated["name"], "Yazılım")
        self.assertEqual(
            updated["keywords"],
            ["Python", "Java"]
        )

    def test_update_enabled_status(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        updated = self.manager.update_rule(
            rule["id"],
            enabled=False
        )

        self.assertFalse(updated["enabled"])

    def test_update_unknown_rule_raises_error(self):

        with self.assertRaises(ValueError):
            self.manager.update_rule(
                "unknown-id",
                name="Yeni isim"
            )

    def test_update_invalid_field_raises_error(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        with self.assertRaises(ValueError):
            self.manager.update_rule(
                rule["id"],
                priority=5
            )

    # -----------------------------------------
    # DELETE
    # -----------------------------------------

    def test_delete_rule(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        self.manager.delete_rule(rule["id"])

        self.assertEqual(
            self.manager.get_rules(),
            []
        )

    def test_delete_renumbers_priorities(self):

        first = self.manager.add_rule(keywords=["Python"])
        second = self.manager.add_rule(keywords=["Java"])
        third = self.manager.add_rule(keywords=["C++"])

        self.manager.delete_rule(second["id"])

        rules = self.manager.get_rules()

        self.assertEqual(
            [rule["priority"] for rule in rules],
            [1, 2]
        )

    def test_delete_unknown_rule_raises_error(self):

        with self.assertRaises(ValueError):
            self.manager.delete_rule("unknown-id")

    # -----------------------------------------
    # PRIORITY
    # -----------------------------------------

    def test_move_rule(self):

        first = self.manager.add_rule(keywords=["Python"])
        second = self.manager.add_rule(keywords=["Java"])
        third = self.manager.add_rule(keywords=["C++"])

        self.manager.move_rule(third["id"], 1)

        rules = self.manager.get_rules()

        self.assertEqual(
            rules[0]["id"],
            third["id"]
        )

        self.assertEqual(
            [rule["priority"] for rule in rules],
            [1, 2, 3]
        )

    def test_move_rule_invalid_priority(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        with self.assertRaises(ValueError):
            self.manager.move_rule(rule["id"], 5)

    # -----------------------------------------
    # VALIDATION
    # -----------------------------------------

    def test_empty_keywords_are_rejected(self):

        with self.assertRaises(ValueError):
            self.manager.add_rule(keywords=[])

    def test_blank_keyword_is_rejected(self):

        with self.assertRaises(ValueError):
            self.manager.add_rule(keywords=["Python", "  "])

    def test_duplicate_keywords_are_rejected(self):

        with self.assertRaises(ValueError):
            self.manager.add_rule(
                keywords=["Python", "python"]
            )

    def test_invalid_keyword_type_is_rejected(self):

        with self.assertRaises(TypeError):
            self.manager.add_rule(
                keywords=["Python", 123]
            )

    def test_invalid_enabled_type_is_rejected(self):

        with self.assertRaises(TypeError):
            self.manager.add_rule(
                keywords=["Python"],
                enabled="True"
            )

    def test_duplicate_rule_ids_are_rejected(self):

        rule = self.manager.add_rule(
            keywords=["Python"]
        )

        duplicate = rule.copy()
        duplicate["priority"] = 2

        with self.assertRaises(ValueError):
            self.manager._validate_collection(
                [rule, duplicate]
            )

    # -----------------------------------------
    # RELOAD
    # -----------------------------------------

    def test_reload_rules(self):

        self.manager.add_rule(
            name="Programlama",
            keywords=["Python"]
        )

        new_manager = RuleManager(
            rules_path=self.rules_path
        )

        self.assertEqual(
            new_manager.get_rules(),
            self.manager.get_rules()
        )


if __name__ == "__main__":
    unittest.main()
