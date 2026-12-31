import unittest
from robust import report


BASE = {"laps": 10, "pit_ms": 1000,
        "compounds": {"slick": {"dry_ms": 90000, "wet_ms": 110000,
                                  "wear_ms": 100, "life": 100},
                      "rain": {"dry_ms": 99000, "wet_ms": 95000,
                               "wear_ms": 200, "life": 100}}}


class RobustReportTests(unittest.TestCase):
    def test_reports_regret_and_stability(self):
        result = report(BASE, {"dry": {}, "wet": {"wet": [[1, 10]]}})
        self.assertEqual(result["baseline"]["compounds"], ("slick", "slick"))
        self.assertEqual(result["stable_count"], 1)
        wet = next(row for row in result["scenarios"] if row["scenario"] == "wet")
        self.assertFalse(wet["baseline_still_optimal"])
        self.assertGreater(wet["regret_ms"], 0)

    def test_does_not_mutate_configuration(self):
        original = dict(BASE)
        report(BASE, {"same": {"pit_ms": 1200}})
        self.assertEqual(BASE, original)

    def test_rejects_empty_sensitivity_set(self):
        with self.assertRaises(ValueError):
            report(BASE, {})


if __name__ == "__main__":
    unittest.main()
