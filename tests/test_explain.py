import json
import unittest
from pathlib import Path

from explain import explain


class ExplainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((Path(__file__).parents[1] / "synthetic-rain.json").read_text())

    def test_trace_reconciles_and_has_stint_boundaries(self):
        result = explain(self.config)
        self.assertEqual(result["schema"], "strategy-decision-trace.v1")
        self.assertEqual(sum(part["pace_ms"] + part["pit_ms"] for part in result["stints"]), result["total_ms"])
        self.assertEqual(result["stints"][0]["from_lap"], 1)
        self.assertEqual(result["stints"][-1]["to_lap"], self.config["laps"])

    def test_assumptions_are_not_hidden(self):
        result = explain(self.config)
        self.assertTrue(result["assumptions"]["synthetic"])
        self.assertEqual(result["assumptions"]["traffic"], "not modelled")

    def test_invalid_rank_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "rank"):
            explain(self.config, 99)


if __name__ == "__main__":
    unittest.main()
