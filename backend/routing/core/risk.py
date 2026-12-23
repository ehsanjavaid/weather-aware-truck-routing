"""Weather risk rules from the brief. Pure functions: no network, no Django."""
from dataclasses import dataclass
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


def wind_limits(load_lb: float) -> tuple[float, float, float, float]:
    """Wind speeds (mph) where Moderate, High, Severe and No Travel start for this load."""
    if load_lb > 40_000:
        return 25, 35, 35, 45  # High is skipped: 35 mph is already Severe
    if load_lb > 30_000:
        return 25, 35, 45, 45  # Severe is skipped: 45 mph is already No Travel
    return 25, 35, 45, 55


RAIN_LIMITS = (0.10, 0.25, 0.50, 1.00)
SNOW_LIMITS = (0.5, 1.0, 2.0, 3.0)


def _level(value: float, limits, last_is_exclusive: bool = False) -> Risk:
    level = sum(value >= limit for limit in limits)
    if last_is_exclusive and value == limits[-1]:
        level -= 1
    return Risk(level)


def wind_risk(mph: float, load_lb: float) -> Risk:
    return _level(mph, wind_limits(load_lb))


# The brief's rain and snow bands share their edges (0.10-0.25, 0.25-0.50): an edge value takes the higher band.
# Only the last limit is exclusive, because the brief writes it as "more than".
def rain_risk(in_hr: float) -> Risk:
    return _level(in_hr, RAIN_LIMITS, last_is_exclusive=True)


def snow_risk(in_hr: float) -> Risk:
    return _level(in_hr, SNOW_LIMITS, last_is_exclusive=True)


def classify(weather: Weather, load_lb: float) -> Risk:
    """A checkpoint is as risky as its worst condition."""
    return max(wind_risk(weather.wind_mph, load_lb), rain_risk(weather.rain_in_hr), snow_risk(weather.snow_in_hr))


def _severity(value: float, limits) -> float:
    level = sum(value >= limit for limit in limits)
    if level == len(limits):
        return float(level)
    low = limits[level - 1] if level else 0
    return level + max(0.0, value - low) / (limits[level] - low)


def severity(weather: Weather, load_lb: float) -> float:
    """The same rules as `classify` on a smooth 0-4 scale, so the heatmap can show weather building up inside a band."""
    return max(
        _severity(weather.wind_mph, wind_limits(load_lb)),
        _severity(weather.rain_in_hr, RAIN_LIMITS),
        _severity(weather.snow_in_hr, SNOW_LIMITS),
    )
