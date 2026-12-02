
import unittest

from organizer.rule_engine import evaluate_rules


class TestRuleEngine(unittest.TestCase):

    def setUp(self):
        self.rules = [
            {
                "id": "1",
                "name": "Programlama",
                "keywords": ["Python", "Java"],
                "target_folder": None,
                "priority": 2,
                "enabled": True
            },
            {
                "id": "2",
                "name": "Üniversite",
                "keywords": ["Ders", "Ödev"],
                "target_folder": None,
                "priority": 1,
                "enabled": True
            }
        ]

    def test_keyword_match(self):
        result = evaluate_rules("Python_Projesi.py", self.rules)

        self.assertEqual(result["id"], "1")

    def test_case_insensitive_match(self):
        result = evaluate_rules("PYTHON_PROJESI.py", self.rules)

        self.assertEqual(result["id"], "1")

    def test_first_priority_wins(self):
        result = evaluate_rules("Python_Ders_Notlari.pdf", self.rules)

        self.assertEqual(result["id"], "2")

    def test_disabled_rule_is_ignored(self):
        self.rules[1]["enabled"] = False

        result = evaluate_rules("Ders_Notlari.pdf", self.rules)

        self.assertIsNone(result)

    def test_no_match_returns_none(self):
        result = evaluate_rules("Tatil_Fotografi.jpg", self.rules)

        self.assertIsNone(result)

    def test_empty_rules_returns_none(self):
        result = evaluate_rules("Python.py", [])

        self.assertIsNone(result)

    def test_empty_filename_raises_error(self):
        with self.assertRaises(ValueError):
            evaluate_rules("", self.rules)

    def test_invalid_filename_type_raises_error(self):
        with self.assertRaises(TypeError):
            evaluate_rules(123, self.rules)


if __name__ == "__main__":
    unittest.main()
