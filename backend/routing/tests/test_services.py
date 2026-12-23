import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from routing.core.corridor import build_grid, project, unproject
from routing.core.geometry import beside_the_midpoint, shared_share, simplify
from routing.core.risk import Weather, classify, severity
from routing.services import routes, weather
from routing.services.http import ServiceError
from routing.services.routes import RoadRoute

NOON = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)

EARTH_MILES = 3958.8


def miles_between(a, b) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MILES * math.asin(math.sqrt(h))


class Geometry(SimpleTestCase):
    def test_simplify_keeps_corners_and_drops_points_on_a_line(self):
        self.assertEqual(simplify([(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]), [(0, 0), (0, 2), (2, 2)])

    def test_detour_points_are_the_right_distance_to_either_side(self):
        start, end = (40.0, -100.0), (40.0, -90.0)
        left, right = (beside_the_midpoint(start, end, share) for share in (0.2, -0.2))
        self.assertAlmostEqual(left[0] + right[0], 80)
        self.assertAlmostEqual(miles_between((40, -95), left) / miles_between(start, end), 0.2, places=2)

    def test_shared_share(self):
        road = [(40, -90 + i / 60) for i in range(100)]
        self.assertEqual(shared_share(road, road), 1)
        self.assertAlmostEqual(shared_share(road, road[:50]), 0.5, delta=0.03)


class Corridor(SimpleTestCase):
    def test_projection_round_trip(self):
        lat, lon = unproject(*project(41.88, -87.63))
        self.assertAlmostEqual(lat, 41.88)
        self.assertAlmostEqual(lon, -87.63)

    def test_long_trips_stay_within_the_lookup_limit_and_cover_the_road(self):
        road = [(47 - i * 0.07, -122 + i * 0.13) for i in range(300)]
        grid = build_grid(road)
        self.assertLessEqual(len(grid.centres), 110)
        for point in road[::25]:
            self.assertLess(min(miles_between(point, centre) for centre in grid.centres), 120)


class Severity(SimpleTestCase):
    def test_whole_part_always_matches_the_risk_level(self):
        for load in (10_000, 35_000, 45_000):
            for tenth in range(0, 700):
                w = Weather(tenth / 10, 0, 0)
                self.assertEqual(int(severity(w, load)), classify(w, load), (tenth / 10, load))


class ForecastAtTime(SimpleTestCase):
    forecast = weather.Forecast(NOON, wind=[10, 20, 30], rain=[0.1, 0.2, 0.3], snow=[0, 1, 2])

    def test_wind_is_blended_and_rain_uses_the_hour_it_fell_in(self):
        self.assertEqual(self.forecast.at(NOON + timedelta(minutes=30)), Weather(15, 0.2, 1))
        self.assertEqual(self.forecast.at(NOON + timedelta(hours=1)), Weather(20, 0.3, 2))

    def test_time_outside_the_forecast_is_an_error_not_a_guess(self):
        for hours in (-1, 2, 5):
            with self.assertRaises(ServiceError):
                self.forecast.at(NOON + timedelta(hours=hours))

    def test_long_trips_share_weather_cells(self):
        points = [(30 + i * 0.01, -120 + i * 0.03) for i in range(1500)]
        self.assertLessEqual(len(set(weather.snap(points))), weather.MAX_CELLS)


class ThreeRoutes(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @staticmethod
    def road(name, bend, seconds=3600):
        points = [(40 + bend * (1 - abs(i - 50) / 50), -90 + i / 50) for i in range(101)]
        return RoadRoute(name, points, [1000.0] * 100, [seconds / 100] * 100)

    def find(self, alternatives, detours):
        with patch.object(routes, "_ask", return_value=alternatives), patch.object(routes, "_detour", side_effect=detours) as detour:
            found = routes.find_routes((40, -90), (40, -88))
        return [r.name for r in found], detour.call_count

    def test_three_alternatives_need_no_detour(self):
        self.assertEqual(self.find([self.road("a", 0), self.road("b", 1), self.road("c", 2)], []), (["a", "b", "c"], 0))

    def test_detours_fill_the_gap_but_repeats_and_very_slow_roads_are_dropped(self):
        detours = [[self.road("same as a", 0)], [self.road("too slow", 1, 7200)], [self.road("c", -1)], [self.road("unused", 2)]]
        self.assertEqual(self.find([self.road("a", 0), self.road("b", 2)], detours), (["a", "b", "c"], 3))

    def test_routes_with_the_same_name_are_told_apart(self):
        north = replace(self.road("I 75 and I 65", 0), roads=("I 65", "I 75", "I 24"))
        south = replace(self.road("I 75 and I 65", 2), roads=("I 75", "I 65", "I 71"))
        names, _ = self.find([north, south, self.road("US 41", 4)], [])
        self.assertEqual(names, ["I 75 and I 65 via I 24", "I 75 and I 65 via I 71", "US 41"])

    def test_no_road(self):
        with self.assertRaisesMessage(ServiceError, "No road route"):
            self.find([], [])

    def test_driving_in_and_out_of_a_detour_point_is_removed(self):
        main = [(0, 0), (0, 1), (1, 1), (2, 1), (1, 1), (0, 1), (0, 2)]
        route = routes._without_spur(RoadRoute("r", main, [1, 2, 3, 3, 2, 4], [1, 2, 3, 3, 2, 4]), 3)
        self.assertEqual((route.points, route.meters, route.seconds), ([(0, 0), (0, 1), (0, 2)], [1, 4], [1, 4]))
