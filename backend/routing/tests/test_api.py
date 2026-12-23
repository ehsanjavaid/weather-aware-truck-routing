from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from routing.services.http import ServiceError
from routing.services.routes import RoadRoute
from routing.services.weather import Forecast

CHICAGO, DALLAS = {"lat": 41.88, "lon": -87.63}, {"lat": 32.78, "lon": -96.8}


def road(name, east, hours):
    """A 200 mile road going north along one longitude."""
    points = [(40 + i * 0.029, east) for i in range(101)]
    return RoadRoute(name, points, [2 * 1609.344] * 100, [hours * 36] * 100)


def windy_in_the_west(places, start, end):
    day = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
    return {p: Forecast(day, [40.0 if p[1] < -92 else 5.0] * 120, [0.0] * 120, [0.0] * 120) for p in places}


class PlanApi(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.trip = {
            "origin": CHICAGO, "destination": DALLAS, "load_lb": 42_000, "interval_miles": 50,
            "departure": (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat(),
        }

    def post(self, **changes):
        return self.client.post("/api/plan", {**self.trip, **changes}, content_type="application/json")

    @patch("routing.planner.forecasts", side_effect=windy_in_the_west)
    @patch("routing.planner.find_routes")
    def test_the_calm_route_wins_over_the_faster_windy_one(self, find_routes, _):
        find_routes.return_value = [road("windy", -94, 4), road("calm", -90, 5)]
        plan = self.post().json()
        self.assertEqual([r["name"] for r in plan["routes"]], ["calm", "windy"])
        self.assertEqual(plan["reason"], "0 Severe miles, against 200 on the next best route.")
        self.assertEqual((plan["can_travel"], plan["missing_routes"]), (True, 1))

        calm = plan["routes"][0]
        self.assertEqual([c["mile"] for c in calm["checkpoints"]], [0, 50, 100, 150, 200])
        self.assertEqual(len(calm["stretches"]), 4)
        eta = [datetime.fromisoformat(c["eta"]) for c in calm["checkpoints"]]
        self.assertEqual(eta[2] - eta[0], timedelta(hours=2.5))
        self.assertTrue(all(len(hours) == 49 for hours in plan["heatmap"]["severity"]))

    @patch("routing.planner.forecasts", side_effect=windy_in_the_west)
    @patch("routing.planner.find_routes", return_value=[road("windy", -94, 4), road("calm", -90, 5)])
    def test_a_lighter_load_lowers_the_risk(self, *_):
        windy = self.post(load_lb=20_000).json()["routes"][1]
        self.assertEqual(windy["miles_by_risk"], [0, 0, 200, 0, 0])  # High, not Severe

    def test_bad_requests_say_what_to_fix(self):
        now = datetime.now(timezone.utc)
        cases = [
            ({"departure": (now - timedelta(days=1)).isoformat()}, "has not passed"),
            ({"departure": (now + timedelta(days=30)).isoformat()}, "next 10 days"),
            ({"destination": CHICAGO}, "same place"),
            ({"interval_miles": 7}, "not a valid choice"),
            ({"load_lb": -1}, "greater than or equal to 0"),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                response = self.post(**change)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.json()["message"])

    @patch("routing.planner.find_routes", side_effect=ServiceError("The routing service is not answering."))
    def test_a_failing_service_is_reported(self, _):
        response = self.post()
        self.assertEqual((response.status_code, response.json()["message"]), (502, "The routing service is not answering."))

    def test_short_searches_do_not_call_the_place_service(self):
        with patch("routing.services.places.get_json") as get_json:
            self.assertEqual(self.client.get("/api/places?q=da").json(), [])
        get_json.assert_not_called()
