"""Summarise each route's risk and choose the best one."""
from dataclasses import dataclass

from .checkpoints import Checkpoint
from .risk import Risk


@dataclass(frozen=True)
class RouteSummary:
    miles: float
    duration_seconds: float
    miles_by_risk: dict[Risk, float]
    average_risk: float  # 0 (Low) to 4 (No Travel), weighted by miles

    @property
    def can_travel(self) -> bool:
        return self.miles_by_risk[Risk.NO_TRAVEL] == 0


def summarise(checkpoints: list[Checkpoint], risks: list[Risk]) -> RouteSummary:
    """The stretch between two checkpoints takes the worse of their two risks, so danger is never understated."""
    if len(checkpoints) != len(risks) or len(checkpoints) < 2:
        raise ValueError("need at least 2 checkpoints and one risk for each")
    by_risk = {risk: 0.0 for risk in Risk}
    for start, end, start_risk, end_risk in zip(checkpoints, checkpoints[1:], risks, risks[1:]):
        by_risk[max(start_risk, end_risk)] += end.mile - start.mile
    total = checkpoints[-1].mile
    average = sum(risk * miles for risk, miles in by_risk.items()) / total if total else float(max(risks))
    return RouteSummary(total, checkpoints[-1].eta_seconds, by_risk, average)


def preference(route: RouteSummary) -> tuple:
    """Sort key, best first: the brief's four rules in order.

    No Travel miles come before them: the brief does not rank No Travel, but it is worse than Severe.
    Rounding stops differences too small to matter from deciding the result.
    """
    return (
        round(route.miles_by_risk[Risk.NO_TRAVEL], 1),
        round(route.miles_by_risk[Risk.SEVERE], 1),
        round(route.miles_by_risk[Risk.HIGH], 1),
        round(route.average_risk, 2),
        route.duration_seconds,
    )


def rank(routes: list[RouteSummary]) -> list[int]:
    """Route positions, best first."""
    return sorted(range(len(routes)), key=lambda i: preference(routes[i]))


def explain(best: RouteSummary, runner_up: RouteSummary | None) -> str:
    """Name the rule that decided it, in words a driver can check against the route cards."""
    if runner_up is None:
        return "Only one route was found."
    reasons = (
        ("{0:.0f} miles in No Travel conditions, against {1:.0f} on the next best route.", lambda r: r.miles_by_risk[Risk.NO_TRAVEL]),
        ("{0:.0f} Severe miles, against {1:.0f} on the next best route.", lambda r: r.miles_by_risk[Risk.SEVERE]),
        ("{0:.0f} High risk miles, against {1:.0f} on the next best route.", lambda r: r.miles_by_risk[Risk.HIGH]),
        ("Lowest average risk: {0:.2f}, against {1:.2f} on the next best route.", lambda r: r.average_risk),
    )
    for (text, value), a, b in zip(reasons, preference(best), preference(runner_up)):
        if a != b:
            return text.format(value(best), value(runner_up))
    minutes = round((runner_up.duration_seconds - best.duration_seconds) / 60)
    return f"Weather risk is equal, and this route is {minutes} minutes faster than the next best." if minutes else "Weather risk and travel time are equal to the next best route."
