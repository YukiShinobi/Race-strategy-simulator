from itertools import combinations
import unittest
from strategy import compare, race_time


class OptimisationTests(unittest.TestCase):
    def test_every_stop_count_against_lap_by_lap_reference(self):
        for laps in range(1, 19):
            for plan in compare(laps):
                trials = combinations(range(1, laps), len(plan.stops))
                expected = min(race_time(laps, stops, 90, 0.08, 21) for stops in trials)
                self.assertAlmostEqual(expected, plan.seconds)

    def test_even_stints(self):
        self.assertEqual(compare(52)[0].stops, (26,))

    def test_discount_changes_the_decision(self):
        self.assertEqual(compare(52, neutral_lap=20)[0].stops, (20,))

    def test_cheap_pits_favour_extra_stops(self):
        self.assertEqual(compare(12, loss=0)[0].stops, (4, 8))

    def test_tie_order(self):
        self.assertEqual([p.stops for p in compare(5, wear=0, loss=0)], [(), (1,), (1, 2)])

    def test_no_impossible_stop(self):
        self.assertEqual(len(compare(1)), 1)
        self.assertEqual(len(compare(2)), 2)

    def test_reject_invalid_scenarios(self):
        for options in ({"laps": 201}, {"neutral_lap": 52}, {"neutral_lap": True},
                        {"neutral_lap": 2, "reduced_loss": 25}, {"wear": float("nan")}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                compare(**options)

    def test_gaps(self):
        plans = compare(25)
        self.assertEqual(plans[0].gap, 0)
        self.assertAlmostEqual(plans[-1].gap, plans[-1].seconds - plans[0].seconds)


class StrategyTests(unittest.TestCase):
    def test_hand_calculated_no_stop(self):
        self.assertEqual(race_time(3, base_lap_s=10, degradation_s=2), 10+12+14)

    def test_stop_resets_age_after_lap(self):
        self.assertEqual(race_time(3, (1,), 10, 2, 5), 10+5+10+12)

    def test_custom_base_is_respected(self):
        self.assertEqual(race_time(2, base_lap_s=42, degradation_s=0), 84)

    def test_zero_degradation_stops_only_add_loss(self):
        self.assertEqual(race_time(5, (2,4), 10, 0, 7), 64)

    def test_invalid_stops(self):
        for stops in ((0,), (3,), (1,1), (1.5,), (True,)):
            with self.subTest(stops=stops), self.assertRaises(ValueError): race_time(3, stops)

    def test_invalid_laps(self):
        for laps in (0,-1,2.5,True):
            with self.subTest(laps=laps), self.assertRaises(ValueError): race_time(laps)

    def test_invalid_parameters(self):
        for kwargs in ({'base_lap_s':0}, {'degradation_s':-1}, {'pit_loss_s':float('nan')}, {'base_lap_s':float('inf')}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): race_time(3, **kwargs)

if __name__ == '__main__': unittest.main()
