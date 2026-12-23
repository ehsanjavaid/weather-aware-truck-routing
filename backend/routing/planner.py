"""Turns one trip request into ranked routes and a heatmap. This is where the services meet the rules."""
from datetime import datetime, timedelta, timezone

from .core.checkpoints import place_checkpoints, split_at_checkpoints
from .core.corridor import build_grid
from .core.geometry import simplify
from .core.recommend import explain, rank, summarise
from .core.risk import classify, severity
from .services.routes import WANTED, find_routes
from .services.weather import forecasts, snap

HEATMAP_HOURS = 48


def plan_trip(origin, destination, departure: datetime, load_lb: float, interval_miles: int) -> dict:
    departure = departure.astimezone(timezone.utc)
    roads = find_routes(origin, destination)
    checkpoints = [place_checkpoints(r.points, r.meters, r.seconds, interval_miles) for r in roads]

    # One forecast set answers everything: the checkpoints at their ETAs and the heatmap at every hour.
    lines = [simplify(r.points, 0.02) for r in roads]
    grid = build_grid([p for line in lines for p in _filled(line)])
    centres = [(round(lat, 2), round(lon, 2)) for lat, lon in grid.centres]
    cells = iter(snap([(c.lat, c.lon) for route in checkpoints for c in route]))
    cells = [[next(cells) for _ in route] for route in checkpoints]
    longest = max(route[-1].eta_seconds for route in checkpoints)
    end = departure + max(timedelta(hours=HEATMAP_HOURS), timedelta(seconds=longest))
    forecast = forecasts([c for route in cells for c in route] + centres, departure, end)

    routes, summaries = [], []
    for road, route, places in zip(roads, checkpoints, cells):
        etas = [departure + timedelta(seconds=c.eta_seconds) for c in route]
        weather = [forecast[place].at(eta) for place, eta in zip(places, etas)]
        risks = [classify(w, load_lb) for w in weather]
        summary = summarise(route, risks)
        summaries.append(summary)
        routes.append({
            "name": road.name,
            "miles": round(summary.miles, 1),
            "duration_seconds": round(summary.duration_seconds),
            "arrival": etas[-1].isoformat(),
            "miles_by_risk": [round(miles, 1) for miles in summary.miles_by_risk.values()],
            "average_risk": round(summary.average_risk, 2),
            "worst_risk": int(max(risks)),
            "checkpoints": [{
                "mile": round(c.mile, 1), "lat": round(c.lat, 5), "lon": round(c.lon, 5), "eta": eta.isoformat(), "risk": int(risk),
                "wind_mph": round(w.wind_mph, 1), "rain_in_hr": round(w.rain_in_hr, 2), "snow_in_hr": round(w.snow_in_hr, 2),
            } for c, eta, risk, w in zip(route, etas, risks, weather)],
            "stretches": [{
                "risk": int(max(a, b)),
                "line": [[round(lon, 5), round(lat, 5)] for lat, lon in simplify(line)],
            } for line, a, b in zip(split_at_checkpoints(road.points, road.meters, route), risks, risks[1:])],
        })

    order = rank(summaries)
    hours = [departure + timedelta(hours=h) for h in range(HEATMAP_HOURS + 1)]
    return {
        "departure": departure.isoformat(),
        "load_lb": load_lb,
        "interval_miles": interval_miles,
        "routes": [routes[i] for i in order],  # best first
        "can_travel": summaries[order[0]].can_travel,
        "reason": explain(summaries[order[0]], summaries[order[1]] if len(order) > 1 else None),
        "missing_routes": max(0, WANTED - len(routes)),
        "heatmap": {
            "rows": grid.rows, "cols": grid.cols, "bounds": grid.bounds, "cells": grid.cells,
            "severity": [[round(severity(forecast[place].at(hour), load_lb), 2) for hour in hours] for place in centres],
        },
    }


def _filled(line, gap: float = 0.08):
    """Add points along long straight pieces, so the heatmap corridor has no holes."""
    for (lat1, lon1), (lat2, lon2) in zip(line, line[1:]):
        steps = max(1, int(max(abs(lat2 - lat1), abs(lon2 - lon1)) / gap))
        for i in range(steps):
            yield lat1 + (lat2 - lat1) * i / steps, lon1 + (lon2 - lon1) * i / steps
    yield line[-1]
