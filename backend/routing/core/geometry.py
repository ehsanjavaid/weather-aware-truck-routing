"""Small map helpers. Points are (lat, lon) everywhere in the backend."""
import math


def beside_the_midpoint(start, end, share: float):
    """A point beside the middle of start-end, `share` of the trip length away. Negative is the other side."""
    lat, lon = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
    squeeze = math.cos(math.radians(lat))  # a degree of longitude is shorter than a degree of latitude
    north, east = end[0] - start[0], (end[1] - start[1]) * squeeze
    return lat - east * share, lon + north * share / squeeze


def simplify(points, tolerance_degrees: float = 0.001):
    """Douglas-Peucker: drop points that do not change the drawn line."""
    if len(points) < 3:
        return list(points)
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (ay, ax), (by, bx) = points[first], points[last]
        dy, dx = by - ay, bx - ax
        length_sq = dx * dx + dy * dy
        worst, worst_sq = None, tolerance_degrees**2
        for i in range(first + 1, last):
            py, px = points[i]
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq)) if length_sq else 0.0
            gap_sq = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if gap_sq > worst_sq:
                worst, worst_sq = i, gap_sq
        if worst is not None:
            keep.add(worst)
            stack += [(first, worst), (worst, last)]
    return [points[i] for i in sorted(keep)]


def shared_share(points, other) -> float:
    """How much of `points` runs along `other` (0-1), compared on a grid of roughly 1 mile."""
    cells = {(round(lat * 60), round(lon * 60)) for lat, lon in points}
    others = {(round(lat * 60) + i, round(lon * 60) + j) for lat, lon in other for i in (-1, 0, 1) for j in (-1, 0, 1)}
    return len(cells & others) / len(cells)
