"""The heatmap grid: evenly spaced squares covering the land around the routes.

Rows and columns are even in Web Mercator, the projection the map uses, so the browser can draw the grid as one
flat image and it lines up with the roads.
"""
import math
from dataclasses import dataclass

EQUATOR_MILES = 24_901
CORRIDOR_MILES = 35
MAX_CELLS = 110  # each cell is one weather lookup


def project(lat: float, lon: float) -> tuple[float, float]:
    return (lon + 180) / 360, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2


def unproject(x: float, y: float) -> tuple[float, float]:
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y)))), x * 360 - 180


@dataclass(frozen=True)
class Grid:
    rows: int
    cols: int
    cells: list[tuple[int, int]]
    centres: list[tuple[float, float]]
    bounds: dict[str, float]


def _cells_near(path, size: float, reach: float) -> set[tuple[int, int]]:
    around = math.ceil(reach / size)
    found = set()
    for x, y in path:
        col, row = math.floor(x / size), math.floor(y / size)
        for r in range(row - around, row + around + 1):
            for c in range(col - around, col + around + 1):
                if math.hypot((c + 0.5) * size - x, (r + 0.5) * size - y) <= reach:
                    found.add((r, c))
    return found


def build_grid(points, max_cells: int = MAX_CELLS) -> Grid:
    path = [project(*p) for p in points]
    middle_lat = sum(p[0] for p in points) / len(points)
    mile = 1 / (EQUATOR_MILES * math.cos(math.radians(middle_lat)))

    spacing = 12.0
    while True:
        cells = _cells_near(path, spacing * mile, max(CORRIDOR_MILES, spacing) * mile)
        if len(cells) <= max_cells:
            break
        spacing *= 1.15  # long trips get bigger squares, never more lookups

    size = spacing * mile
    top, left = min(r for r, _ in cells), min(c for _, c in cells)
    rows, cols = max(r for r, _ in cells) - top + 1, max(c for _, c in cells) - left + 1
    ordered = sorted(cells)
    north, west = unproject(left * size, top * size)
    south, east = unproject((left + cols) * size, (top + rows) * size)
    return Grid(
        rows, cols,
        [(r - top, c - left) for r, c in ordered],
        [unproject((c + 0.5) * size, (r + 0.5) * size) for r, c in ordered],
        {"north": north, "south": south, "east": east, "west": west},
    )
