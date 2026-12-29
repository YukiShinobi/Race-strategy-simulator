import unittest
from robust import stress
from rules import validate_allocation
from sensitivity import compare_cases
from risk import regret


SOFT = dict(dry_ms=90000, wet_ms=110000, wear_ms=100, life=100)
WET = dict(dry_ms=99000, wet_ms=95000, wear_ms=200, life=100)
BASE = dict(laps=10, pit_ms=1000, compounds={"slick": SOFT, "rain": WET})


class RobustnessTests(unittest.TestCase):
    def test_explicit_variants_show_decision_change(self):
        result = stress(BASE, [{"name": "dry"}, {"name": "rain", "wet": [[4, 7]]}])
        self.assertEqual(result["variant_count"], 2)
        self.assertFalse(result["stable"])
        self.assertLessEqual(result["min_ms"], result["max_ms"])
        risk = regret(result)
        self.assertEqual(risk["best_ms"], result["min_ms"])
        self.assertGreaterEqual(risk["max_regret_ms"], 0)

    def test_allocation_reports_missing_sets(self):
        self.assertEqual(validate_allocation({"compounds": ("soft", "soft", "medium")}, {"soft": 1, "medium": 1}),
                         {"valid": False, "used": {"soft": 2, "medium": 1}, "missing": {"soft": 1}})

    def test_sensitivity_is_named_and_deterministic(self):
        result = compare_cases([{"name": "normal"}, {"name": "cheap pit", "loss": 0}])
        self.assertTrue(result["changed"])
        self.assertEqual([row["name"] for row in result["cases"]], ["normal", "cheap pit"])


if __name__ == "__main__":
    unittest.main()
