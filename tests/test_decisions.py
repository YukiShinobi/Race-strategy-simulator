"""Synthetic comparisons using the independent lap ledger and fixed plan costs."""
import json
from pathlib import Path
import unittest

from audit import audit
from forecast import compare
from scenario import optimize

ROOT = Path(__file__).parents[1]
RACE = json.loads((ROOT / "synthetic-rain.json").read_text())
FORECASTS = json.loads((ROOT / "synthetic-forecasts.json").read_text())
TYRE = dict(dry_ms=1000, wet_ms=2000, wear_ms=100, life=8, cliff_age=2, cliff_ms=700)
CASE = dict(laps=6, start="A", compounds={"A": TYRE}, pit_ms=1000)


class DecisionTests(unittest.TestCase):
    def test_cliff_pauses_and_resets(self):
        cfg = dict(CASE, start_age=1, vsc=[[2, 3]], vsc_lap_ms=1400, pit_windows=[[4, 4]])
        plans = optimize(cfg)
        stop = next(p for p in plans if p["stops"])
        self.assertEqual([l["cliff_ms"] for l in stop["ledger"]], [0, 0, 0, 700, 0, 0])
        self.assertEqual(stop["total_ms"], 1100 + 2800 + 1900 + 1000 + 2100)
        for age in range(4):
            for plan in optimize(dict(cfg, start_age=age)):
                self.assertEqual(plan["total_ms"], plan["ledger"][-1]["cumulative_ms"])

    def test_two_different_neutralisations(self):
        cfg = dict(CASE, vsc=[[2, 2]], vsc_lap_ms=1500, vsc_pit_ms=40, wet=[[2, 4]],
                   safety_car=[[4, 4]], sc_lap_ms=2400, sc_pit_ms=100)
        plan, = optimize(cfg, history=dict(through=6, stops=[2, 4], compounds=["A"]*3))
        self.assertEqual([r["pace_ms"] for r in plan["ledger"]], [1000,1500,2000,2400,1000,1100])
        self.assertEqual(plan["total_ms"], 9140)
        self.assertEqual([r["pit_ms"] for r in plan["ledger"]], [0,40,0,100,0,0])

    def test_history_locks_actual_choices_and_staying_out(self):
        plans = optimize(RACE, history=dict(through=5, stops=[], compounds=["soft"]))
        self.assertEqual(plans[0]["stops"], (6,))
        plans = optimize(RACE, history=dict(through=5, stops=[4], compounds=["soft", "hard"]))
        self.assertEqual(plans[0]["stops"], (4, 6))
        self.assertEqual(plans[0]["compounds"], ("soft", "hard", "inter"))
        with self.assertRaisesRegex(ValueError, "no feasible"):
            optimize(
                dict(CASE, compounds={"A": dict(TYRE, sets=1)}),
                history=dict(through=4, stops=[2], compounds=["A", "A"]))

    def test_opportunity_cost(self):
        result = audit(RACE, dict(stops=[6], compounds=["soft", "inter"]))
        self.assertEqual(result["lost_ms"], 21400)
        self.assertEqual(result["cumulative"][-1]["pit_delta_ms"], 11000)
        self.assertEqual(result["cumulative"][-1]["pace_delta_ms"], 10400)
        self.assertEqual(result["cumulative"][3]["total_delta_ms"], -10000)
        with self.assertRaises(ValueError):
            audit(RACE, dict(stops=[7], compounds=["soft", "inter"]))

    def test_forecast_rankings_and_no_stop(self):
        result = compare(RACE, FORECASTS)
        self.assertEqual((result["expected_first_stop"], result["minimax_first_stop"]), (6, 5))
        first, second = result["calls"][:2]
        self.assertEqual([first["worst_regret_ms"], second["worst_regret_ms"]], [21400,300])
        self.assertAlmostEqual(first["expected_ms"], (120*1098000 + 1150250 + 1219550)/122,
                               delta=0.01)
        self.assertIsNone(compare(dict(CASE, pit_windows=[]), {"dry":{"weight":1}})["expected_first_stop"])

    def test_bad_forecasts_and_constraints(self):
        for bad in ({}, {"rain":{"weight":True}}, {"x":{"weight":1,"pit_ms":0}}):
            with self.assertRaises(ValueError):
                compare(RACE, bad)
        for change in (dict(vsc=[[1, 1]]), dict(vsc=[[4, 5]], vsc_lap_ms=1500),
                       dict(compounds={"soft":dict(TYRE, cliff_age=False)})):
            with self.assertRaises(ValueError):
                optimize(RACE | change)
        for stops in ([4, 4], [5, 4], [6], [2], [True]):
            with self.assertRaises(ValueError):
                optimize(RACE, history=dict(through=5, stops=stops, compounds=["soft"]*(len(stops)+1)))
