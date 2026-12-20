"""Synthetic tyre inventory and decision costs, checked against lap simulation."""
from itertools import combinations, product
import unittest

from scenario import optimize

TYRE = dict(dry_ms=1000, wet_ms=2000, wear_ms=100, life=8)
BASE = dict(laps=6, pit_ms=100, compounds={"A": TYRE, "B": dict(TYRE, dry_ms=1200)})


class ConstraintTests(unittest.TestCase):
    def test_limited_sets_save_fast_tyre_for_longer_stint(self):
        cfg = dict(BASE, pit_windows=[[2,2]], compounds={
            "A": dict(TYRE, sets=1), "B": BASE["compounds"]["B"]})
        self.assertEqual(optimize(cfg)[0]["compounds"], ("B", "A"))
        locked = optimize(dict(cfg, start="A"))
        self.assertEqual([p["compounds"] for p in locked], [("A",), ("A", "B")])
        with self.assertRaisesRegex(ValueError, "no feasible"):
            optimize(dict(BASE, compounds={"A":dict(TYRE, sets=0)}))

    def test_variety_changes_feasible_strategies(self):
        plans = optimize(dict(BASE, min_compounds=2))
        self.assertEqual([len(p["stops"]) for p in plans], [2, 1])
        self.assertTrue(all(len(set(p["compounds"])) == 2 for p in plans))
        with self.assertRaisesRegex(ValueError, "no feasible"):
            optimize(dict(BASE, min_compounds=3))

    def test_used_start_counts_towards_life_even_behind_safety_car(self):
        cfg = dict(BASE, start="A", start_age=6, safety_car=[[1,1]],
                   sc_lap_ms=3000, pit_windows=[[2,3]])
        best = optimize(cfg)[0]
        self.assertEqual(best["stops"][0], 2)
        self.assertEqual([r["wear_age"] for r in best["ledger"][:3]], [6,6,0])
        self.assertEqual(best["ledger"][1]["pace_ms"], 1600)
        with self.assertRaisesRegex(ValueError, "no feasible"):
            optimize(dict(cfg, pit_windows=[[3,3]]))

    def test_warmup_waits_for_first_green_lap(self):
        cfg = dict(BASE, safety_car=[[1,2],[4,4]], sc_lap_ms=3000,
                   compounds={"A": dict(TYRE, warmup_ms=800)}, pit_windows=[[3,3]])
        zero, one = optimize(cfg)
        self.assertEqual(zero["stops"], ())
        self.assertEqual([r["warmup_ms"] for r in one["ledger"]], [0,0,800,0,800,0])
        self.assertEqual(one["total_ms"], one["ledger"][-1]["cumulative_ms"])
        used = optimize(dict(cfg, start="A", start_age=1, pit_windows=[]))[0]
        self.assertFalse(any(r["warmup_ms"] for r in used["ledger"]))

    def test_compare_all_first_calls_against_exhaustive_simulation(self):
        tyres = {"A": dict(TYRE, sets=1), "B": dict(TYRE, wet_ms=900, warmup_ms=50, sets=2)}
        cfg = dict(BASE, wet=[[3,5]], safety_car=[[2,2]], sc_lap_ms=2000, sc_pit_ms=20,
                   pit_windows=[[1,3],[5,5]], min_compounds=2, compounds=tyres)
        expected = {}
        for count in [1,2]:
            for stops in combinations([1,2,3,5], count):
                for names in product(tyres, repeat=count+1):
                    if names.count("A") != 1:
                        continue
                    total = age = index = 0
                    for lap in range(1,7):
                        tyre = tyres[names[index]]
                        if lap == 2:
                            total += 2000
                        else:
                            total += tyre["wet_ms" if 3 <= lap <= 5 else "dry_ms"] + age*100
                            if not age:
                                total += tyre.get("warmup_ms", 0)
                            age += 1
                        if lap in stops:
                            total += 20 if lap == 2 else 100
                            age = 0
                            index += 1
                    plan = total, count, stops, names
                    expected[stops[0]] = min(plan, expected.get(stops[0], plan))
        ranked = optimize(cfg, first_stops=True)
        self.assertEqual([(r["total_ms"], len(r["stops"]), r["stops"], r["compounds"])
                          for r in ranked], sorted(expected.values()))
        self.assertEqual([r["gap_ms"] for r in ranked],
                         [r["total_ms"] - optimize(cfg)[0]["total_ms"] for r in ranked])
        self.assertEqual(optimize(dict(BASE, pit_windows=[]), first_stops=True)[0]["first_stop"], None)

    def test_invalid_constraints(self):
        for change in [dict(min_compounds=True), dict(start_age=1), dict(start="A", start_age=-1),
                       dict(compounds={"A":dict(TYRE, sets=4)}),
                       dict(compounds={"A":dict(TYRE, warmup_ms=-1)})]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                optimize(dict(BASE, **change))
