"""Hourly forecasts from Open-Meteo, for many places at once."""
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from django.core.cache import cache

from routing.core.risk import Weather

from .http import ServiceError, get_json

URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = ("wind_speed_10m", "rain", "showers", "snowfall")
BATCH = 100
CELL_SIZES = (0.1, 0.2, 0.4, 0.8)  # degrees
MAX_CELLS = 200  # with the heatmap, two or three long trips fit in the free 600 lookups a minute


@dataclass(frozen=True)
class Forecast:
    start: datetime  # time of the first hourly value, UTC
    wind: list[float]
    rain: list[float]
    snow: list[float]

    def at(self, moment: datetime) -> Weather:
        hours = (moment - self.start).total_seconds() / 3600
        now = math.floor(hours)
        if now < 0 or now + 1 >= len(self.wind):
            raise ServiceError("The forecast does not reach the end of this trip. Choose an earlier departure.")
        # Wind is measured at the hour, so blend the hours on both sides.
        # Rain and snow are totals for the hour that just ended, so the next value covers this moment.
        wind = self.wind[now] + (self.wind[now + 1] - self.wind[now]) * (hours - now)
        return Weather(wind, self.rain[now + 1], self.snow[now + 1])


def snap(points) -> list[tuple[float, float]]:
    """Round places to shared weather cells, so nearby checkpoints reuse one lookup. Long trips get larger cells."""
    for size in CELL_SIZES:
        cells = [(round(round(lat / size) * size, 2), round(round(lon / size) * size, 2)) for lat, lon in points]
        if len(set(cells)) <= MAX_CELLS:
            break
    return cells


def forecasts(places, start: datetime, end: datetime) -> dict[tuple[float, float], Forecast]:
    """Forecasts for whole UTC days covering start to end, keyed by place."""
    first, last = start.date(), (end + timedelta(hours=1)).date()
    unique = list(dict.fromkeys(places))
    keys = {place: f"weather:{place[0]:.2f},{place[1]:.2f}:{first}:{last}" for place in unique}
    cached = cache.get_many(keys.values())
    missing = [place for place in unique if keys[place] not in cached]
    batches = [missing[i:i + BATCH] for i in range(0, len(missing), BATCH)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        fetched = [item for batch in pool.map(lambda b: _fetch(b, first, last), batches) for item in batch]
    fresh = dict(zip(missing, fetched))
    cache.set_many({keys[place]: forecast for place, forecast in fresh.items()}, 1800)
    return {place: fresh.get(place) or cached[keys[place]] for place in unique}


def _fetch(places, first, last) -> list[Forecast]:
    status, body = get_json(URL, {
        "latitude": ",".join(f"{lat:.2f}" for lat, _ in places),
        "longitude": ",".join(f"{lon:.2f}" for _, lon in places),
        "hourly": ",".join(FIELDS), "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "GMT",
        "start_date": first.isoformat(), "end_date": last.isoformat(),
    }, "weather")
    if status != 200:
        raise ServiceError("The weather service could not return a forecast for these dates.")
    results = body if isinstance(body, list) else [body]
    if len(results) != len(places):
        raise ServiceError("The weather service returned an incomplete forecast. Try again in a minute.")
    return [_read(result["hourly"]) for result in results]


def _read(hourly: dict) -> Forecast:
    columns = [hourly[field] for field in FIELDS]
    hours = next((i for i, row in enumerate(zip(*columns)) if None in row), len(hourly["time"]))
    wind, rain, showers, snow = (column[:hours] for column in columns)
    start = datetime.fromisoformat(hourly["time"][0]).replace(tzinfo=timezone.utc)
    return Forecast(start, wind, [a + b for a, b in zip(rain, showers)], snow)
