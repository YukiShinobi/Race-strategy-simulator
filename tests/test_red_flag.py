import unittest
from red_flag import compare_restart_options, replay_red_flag, restart_summary

def ledger():
    return [{"lap": lap, "compound": "medium", "wear_age": lap - 1,
             "pace_ms": 90000 + lap, "pit_ms": 0} for lap in range(1, 6)]

class RedFlagRestartTests(unittest.TestCase):
    def test_restart_resets_age_and_keeps_completed_laps(self):
        result = replay_red_flag(ledger(), 3, restart_loss_ms=250, restart_compound="soft")
        self.assertEqual([row["wear_age"] for row in result], [0, 1, 2, 0, 0])
        self.assertEqual([row["compound"] for row in result],
                         ["medium", "medium", "medium", "soft", "medium"])
        self.assertFalse(result[2]["red_flag_restart"])
        self.assertTrue(result[3]["red_flag_restart"])
        self.assertEqual(result[3]["restart_loss_ms"], 250)
        self.assertEqual(result[-1]["cumulative_ms"], sum(row["pace_ms"] for row in result) + 250)

    def test_summary_is_reproducible_and_explicit(self):
        summary = restart_summary(ledger(), 2, restart_loss_ms=100)
        self.assertEqual(summary["restart_lap"], 3)
        self.assertEqual(summary["completed_laps"], 2)
        self.assertEqual(summary["remaining_laps"], 3)
        self.assertEqual(summary["total_ms"], sum(row["pace_ms"] for row in ledger()) + 100)
        self.assertEqual(len(summary["assumptions"]), 3)

    def test_options_are_ranked_without_mutating_input(self):
        source = ledger()
        ranked = compare_restart_options(
            source, 2, [{"name": "clean", "restart_loss_ms": 0},
                        {"name": "slow", "restart_loss_ms": 500}],
        )
        self.assertEqual([item["name"] for item in ranked], ["clean", "slow"])
        self.assertEqual(source[2]["wear_age"], 2)

    def test_rejects_bad_boundary_and_duplicate_names(self):
        with self.assertRaises(ValueError):
            replay_red_flag(ledger(), 5)
        with self.assertRaises(ValueError):
            compare_restart_options(ledger(), 2, [{"name": "x"}, {"name": "x"}])

    def test_rejects_non_consecutive_ledger(self):
        rows = ledger()
        rows[2]["lap"] = 4
        with self.assertRaises(ValueError):
            restart_summary(rows, 2)

if __name__ == "__main__":
    unittest.main()
