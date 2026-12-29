from pathlib import Path
import json
import unittest

from scenario import audit_plan, optimize
from strategy import compare

SOFT = dict(dry_ms=90000, wet_ms=110000, wear_ms=100, life=100)
WET = dict(dry_ms=99000, wet_ms=95000, wear_ms=200, life=100)
BASE = dict(laps=10, pit_ms=1000, compounds={"slick": SOFT, "rain": WET})


class ScenarioTests(unittest.TestCase):
    def test_choice_and_locked_start(self):
        self.assertEqual(optimize(BASE)[0]["compounds"], ("slick", "slick"))
        self.assertEqual(optimize(dict(BASE, start="rain", pit_ms=3000))[0]["stops"], (1,))

    def test_weather_transitions(self):
        best = optimize(dict(BASE, wet=[[4, 7]]))[0]
        self.assertEqual(best["compounds"], ("slick", "rain", "slick"))
        self.assertEqual(best["stops"], (3, 7))

    def test_safety_car_overrides_weather_and_freezes_age(self):
        best = optimize(dict(BASE, safety_car=[[4, 5]], sc_pit_ms=100,
                             sc_lap_ms=125000, wet=[[4, 5]]))[0]
        self.assertEqual(best["stops"], (4,))
        self.assertEqual([r["pace_ms"] for r in best["ledger"][3:6]], [125000,125000,90000])
        self.assertEqual(best["ledger"][3]["pit_ms"], 100)

    def test_restricted_windows_and_closed_lane(self):
        result = optimize(dict(BASE, pit_windows=[[2, 3], [8, 8]]))
        self.assertEqual(next(r["stops"] for r in result if len(r["stops"]) == 1), (3,))
        self.assertEqual([r["stops"] for r in optimize(dict(BASE, pit_windows=[]))], [()])

    def test_life_counts_neutralised_laps(self):
        cfg = dict(BASE, compounds={"test":dict(SOFT, life=4)}, safety_car=[[1, 5]], sc_lap_ms=120000)
        self.assertEqual(len(optimize(cfg)[0]["stops"]), 2)
        with self.assertRaisesRegex(ValueError, "no feasible"):
            optimize(dict(cfg, pit_windows=[[5, 6]]))

    def test_ledger_reconciles_and_resets(self):
        cfg = json.loads((Path(__file__).parents[1] / "synthetic-rain.json").read_text())
        for plan in optimize(cfg):
            running = 0
            for row in plan["ledger"]:
                running += row["pace_ms"] + row["pit_ms"]
                self.assertEqual(row["cumulative_ms"], running)
                if row["lap"] - 1 in plan["stops"]:
                    self.assertEqual(row["wear_age"], 0)
            self.assertEqual(plan["total_ms"], running)

    def test_single_compound_agrees_with_classic_model(self):
        result = optimize(dict(BASE, compounds={"slick":SOFT}))
        for classic, new in zip(compare(10, wear=0.1, loss=1), result, strict=True):
            self.assertEqual(classic.stops, new["stops"])
            self.assertAlmostEqual(classic.seconds, new["total_ms"]/1000)

    def test_invalid_scenarios(self):
        for changes in (dict(start="missing"), dict(wet=[[4,3]]), dict(pit_windows=[[1,10]]),
                        dict(laps=True), dict(sc_pit_ms=2000), dict(safety_car=[[2,3]]),
                        dict(compounds={"bad":dict(SOFT, life=0)}), dict(wett=[])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                optimize(dict(BASE, **changes))

    def test_audit_reconciles_reproducible_plan(self):
        plan = optimize(BASE)[0]
        self.assertTrue(audit_plan(BASE, plan)["valid"])
        broken = dict(plan, total_ms=plan["total_ms"] + 1)
        with self.assertRaisesRegex(ValueError, "total"):
            audit_plan(BASE, broken)
