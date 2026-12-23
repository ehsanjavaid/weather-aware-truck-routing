from django.test import SimpleTestCase

from routing.core.checkpoints import METERS_PER_MILE, Checkpoint, place_checkpoints
from routing.core.recommend import rank, summarise
from routing.core.risk import Risk, Weather, classify, rain_risk, snow_risk, wind_risk

L, M, H, S, X = Risk


class RiskRules(SimpleTestCase):
    def check(self, rule, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(rule(value), expected)

    def test_wind_with_a_light_load(self):
        self.check(lambda mph: wind_risk(mph, 10_000),
                   [(0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H), (45, S), (54.9, S), (55, X)])

    def test_rain(self):
        self.check(rain_risk, [(0, L), (0.09, L), (0.10, M), (0.25, H), (0.50, S), (1.00, S), (1.01, X)])

    def test_snow(self):
        self.check(snow_risk, [(0, L), (0.49, L), (0.5, M), (1.0, H), (2.0, S), (3.0, S), (3.1, X)])

    def test_load_rules_apply_only_above_the_limit(self):
        cases = [(50, 30_000, S), (50, 30_001, X), (40, 40_000, H), (40, 40_001, S), (55, 0, X), (30, 80_000, M)]
        for mph, load, expected in cases:
            with self.subTest(mph=mph, load=load):
                self.assertEqual(wind_risk(mph, load), expected)

    def test_worst_condition_decides(self):
        self.assertEqual(classify(Weather(10, 0.3, 0), 20_000), H)
        self.assertEqual(classify(Weather(10, 0.3, 2.5), 20_000), S)


class Checkpoints(SimpleTestCase):
    def place(self, miles, seconds, interval):
        points = [(40.0, -90.0 + i) for i in range(len(miles) + 1)]
        return place_checkpoints(points, [m * METERS_PER_MILE for m in miles], seconds, interval)

    def test_spacing_and_eta(self):
        cps = self.place([60, 60], [3600, 7200], 25)
        self.assertEqual([round(c.mile) for c in cps], [0, 25, 50, 75, 100, 120])
        self.assertEqual([round(c.eta_seconds) for c in cps], [0, 1500, 3000, 5400, 8400, 10800])
        self.assertAlmostEqual(cps[1].lon, -90 + 25 / 60)

    def test_destination_is_not_repeated(self):
        self.assertEqual([round(c.mile) for c in self.place([100], [7200], 50)], [0, 50, 100])

    def test_trip_shorter_than_the_interval(self):
        self.assertEqual([round(c.mile) for c in self.place([8], [900], 50)], [0, 8])

    def test_car_speeds_are_capped_for_trucks(self):
        self.assertAlmostEqual(self.place([65], [2400], 50)[-1].eta_seconds, 3600)  # 97 mph by car


class Recommendation(SimpleTestCase):
    def route(self, risks, hours=10.0):
        """One checkpoint every 10 miles."""
        last = len(risks) - 1
        return summarise([Checkpoint(i * 10, 0, 0, hours * 3600 * i / last) for i in range(len(risks))], risks)

    def test_a_stretch_takes_its_worse_end(self):
        r = self.route([L, H, L, L])
        self.assertEqual((r.miles_by_risk[H], r.miles_by_risk[L]), (20, 10))
        self.assertAlmostEqual(r.average_risk, 40 / 30)

    def test_each_rule_decides_in_order(self):
        cases = {
            "no travel": (self.route([S, S, S], 20), self.route([L, L, X], 5)),
            "severe": (self.route([H, H, H], 20), self.route([L, L, S], 5)),
            "high": (self.route([M, M, M], 20), self.route([L, L, H], 5)),
            "average": (self.route([L, L, M], 20), self.route([M, M, M], 5)),
            "time": (self.route([L, L, L], 5), self.route([L, L, L], 6)),
        }
        for rule, (better, worse) in cases.items():
            with self.subTest(rule=rule):
                self.assertEqual(rank([worse, better]), [1, 0])

    def test_no_travel_is_flagged(self):
        self.assertFalse(self.route([L, X]).can_travel)
        self.assertTrue(self.route([L, S]).can_travel)
