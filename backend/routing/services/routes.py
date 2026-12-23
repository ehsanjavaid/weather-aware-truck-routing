"""Three different routes from the public OSRM server.

OSRM often returns fewer than 3 alternatives on long trips. The missing ones are made by routing through a point
beside the trip, then dropping any result that mostly repeats a route we already have.
"""
import threading
import time
from dataclasses import dataclass, replace

from django.core.cache import cache

from routing.core.geometry import beside_the_midpoint, shared_share

from .http import ServiceError, get_json

URL = "https://router.project-osrm.org/route/v1/driving/"
WANTED = 3
DETOURS = (0.12, -0.12, 0.25, -0.25)  # how far to the side, as a share of the trip length
MAX_SHARED = 0.75
MAX_SLOWER = 1.6

_lock = threading.Lock()
_last_call = 0.0


@dataclass(frozen=True)
class RoadRoute:
    name: str
    points: list[tuple[float, float]]
    meters: list[float]
    seconds: list[float]
    roads: tuple[str, ...] = ()  # longest first


def _ask(stops, alternatives: int = 0) -> list[RoadRoute]:
    global _last_call
    with _lock:  # the public server asks for at most 1 request a second
        time.sleep(max(0.0, _last_call + 1 - time.monotonic()))
        _last_call = time.monotonic()
    path = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in stops)
    _, body = get_json(URL + path, {
        "alternatives": alternatives or "false", "overview": "full", "geometries": "geojson",
        "annotations": "duration,distance", "steps": "true",
    }, "routing")
    if body.get("code") in ("NoRoute", "NoSegment"):
        return []
    if body.get("code") != "Ok":
        raise ServiceError("The routing service could not plan this trip. Try again in a minute.")
    return [_read(route) for route in body["routes"]]


def _read(route: dict) -> RoadRoute:
    points = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
    meters = [m for leg in route["legs"] for m in leg["annotation"]["distance"]]
    seconds = [s for leg in route["legs"] for s in leg["annotation"]["duration"]]
    if len(points) != len(meters) + 1:
        raise ServiceError("The routing service returned an incomplete route. Try again in a minute.")
    roads, name = _roads(route)
    return RoadRoute(name, points, meters, seconds, roads)


def _roads(route: dict) -> tuple[tuple[str, ...], str]:
    """The roads used, longest first, and a name made of the 2 longest in driving order."""
    miles: dict[str, float] = {}
    for leg in route["legs"]:
        for step in leg["steps"]:
            road = (step.get("ref") or step.get("name") or "").split(";")[0].strip()
            if road:
                miles[road] = miles.get(road, 0) + step["distance"]
    longest = tuple(sorted(miles, key=miles.get, reverse=True))
    return longest, " and ".join(road for road in miles if road in longest[:2]) or "Local roads"


def _tell_apart(routes: list[RoadRoute]) -> list[RoadRoute]:
    """When routes share a name, add the longest road that only this one uses."""
    named = []
    for route in routes:
        twins = [other for other in routes if other is not route and other.name == route.name]
        own = next((road for road in route.roads if all(road not in twin.roads for twin in twins)), None)
        named.append(replace(route, name=f"{route.name} via {own}") if twins and own else route)
    return named


def _without_spur(route: RoadRoute, via_index: int) -> RoadRoute:
    """A detour point can sit off the main road, which makes the truck drive in and back out. Cut that part."""
    before, after = via_index, via_index
    while before > 0 and after < len(route.points) - 1 and route.points[before - 1] == route.points[after + 1]:
        before, after = before - 1, after + 1
    return replace(route, points=route.points[:before] + route.points[after:],
                   meters=route.meters[:before] + route.meters[after:], seconds=route.seconds[:before] + route.seconds[after:])


def _detour(origin, destination, share: float) -> list[RoadRoute]:
    via = beside_the_midpoint(origin, destination, share)
    routes = _ask([origin, via, destination])
    trimmed = []
    for route in routes:
        nearest = min(range(len(route.points)), key=lambda i: (route.points[i][0] - via[0]) ** 2 + (route.points[i][1] - via[1]) ** 2)
        trimmed.append(_without_spur(route, nearest))
    return trimmed


def find_routes(origin, destination) -> list[RoadRoute]:
    key = "routes:%.4f,%.4f:%.4f,%.4f" % (*origin, *destination)
    if (cached := cache.get(key)) is not None:
        return cached

    found = _ask([origin, destination], alternatives=WANTED)[:WANTED]
    if not found:
        raise ServiceError("No road route connects these two places.")
    fastest = min(sum(r.seconds) for r in found)
    for share in DETOURS:
        if len(found) >= WANTED:
            break
        for route in _detour(origin, destination, share):
            different = all(shared_share(route.points, known.points) <= MAX_SHARED for known in found)
            if different and sum(route.seconds) <= fastest * MAX_SLOWER:
                found.append(route)
    found = _tell_apart(found)
    cache.set(key, found, 3600)
    return found
