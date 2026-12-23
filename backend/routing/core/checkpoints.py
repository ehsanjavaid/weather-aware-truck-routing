"""Place checkpoints along a route and work out when the truck reaches each one."""
from dataclasses import dataclass

METERS_PER_MILE = 1609.344
MAX_TRUCK_MPH = 65  # free routers return car timings, so no stretch may be faster than this


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    lat: float
    lon: float
    eta_seconds: float  # after departure


def truck_seconds(meters: float, car_seconds: float) -> float:
    return max(car_seconds, meters / METERS_PER_MILE / MAX_TRUCK_MPH * 3600)


def place_checkpoints(points, meters, car_seconds, interval_miles: float) -> list[Checkpoint]:
    """`points` are (lat, lon). `meters[i]` and `car_seconds[i]` describe the leg from point i to i + 1.

    Returns the origin, one checkpoint every `interval_miles`, and the destination.
    """
    if interval_miles <= 0:
        raise ValueError("interval_miles must be positive")
    if len(points) < 2 or not len(meters) == len(car_seconds) == len(points) - 1:
        raise ValueError("a route needs at least 2 points and one distance and duration per leg")

    checkpoints = [Checkpoint(0.0, *points[0], 0.0)]
    travelled = elapsed = 0.0
    step = 1
    for (lat1, lon1), (lat2, lon2), leg_m, leg_car_s in zip(points, points[1:], meters, car_seconds):
        leg_miles, leg_s = leg_m / METERS_PER_MILE, truck_seconds(leg_m, leg_car_s)
        while leg_miles > 0 and step * interval_miles <= travelled + leg_miles:
            mile = step * interval_miles
            part = (mile - travelled) / leg_miles
            checkpoints.append(Checkpoint(mile, lat1 + (lat2 - lat1) * part, lon1 + (lon2 - lon1) * part, elapsed + leg_s * part))
            step += 1
        travelled += leg_miles
        elapsed += leg_s

    end = Checkpoint(travelled, *points[-1], elapsed)
    if travelled - checkpoints[-1].mile < 0.1 and len(checkpoints) > 1:
        checkpoints[-1] = end  # the last interval landed on the destination
    else:
        checkpoints.append(end)
    return checkpoints


def split_at_checkpoints(points, meters, checkpoints: list[Checkpoint]) -> list[list[tuple[float, float]]]:
    """The road between each pair of checkpoints, so every stretch can be drawn in its own risk colour."""
    stretches = []
    travelled, i = 0.0, 0  # points[i] is the last one reached, `travelled` miles from the origin
    for start, end in zip(checkpoints, checkpoints[1:]):
        line = [(start.lat, start.lon)]
        while i < len(meters) and travelled + meters[i] / METERS_PER_MILE < end.mile:
            travelled += meters[i] / METERS_PER_MILE
            i += 1
            line.append(points[i])
        line.append((end.lat, end.lon))
        stretches.append(line)
    return stretches
