import math
from typing import List, NamedTuple, Tuple

from .model import ACRE_SQFT, FT_INTL, FT_US, SURVEY_UNITS, UNITS, Call, InputError, Parcel, ratio_of


class Solved(NamedTuple):
    delta: float
    arc: float
    chord: float
    tangent: float


class Walk(NamedTuple):
    points: List[Tuple[float, float]]
    lengths: List[float]
    solved: List[Solved]
    d_north: float
    d_east: float
    linear: float
    perimeter: float
    area: float


def solve_curve(call: Call) -> Solved:
    """Missing curve items from the radius and one of delta, chord or arc (in that order of preference)."""
    radius = call.radius
    if call.delta is not None:
        delta = call.delta
    elif call.chord is not None:
        if call.chord >= 2 * radius:
            raise InputError("a curve chord must be shorter than twice the radius")
        delta = 2 * math.asin(call.chord / (2 * radius))
    else:
        delta = (call.arc or 0.0) / radius
    if not 0 < delta < math.pi:
        raise InputError("a curve central angle must be above 0 and under 180 degrees")
    return Solved(delta, radius * delta, 2 * radius * math.sin(delta / 2), radius * math.tan(delta / 2))


def foot_metres(unit: str) -> float:
    return float(FT_US if unit in SURVEY_UNITS else FT_INTL)


def square_units_to_acres(area: float, unit: str) -> float:
    metres = float(UNITS[unit])
    return area * metres * metres / (foot_metres(unit) ** 2 * ACRE_SQFT)


def walk(parcel: Parcel) -> Walk:
    north = east = perimeter = 0.0
    points = [(0.0, 0.0)]
    lengths: List[float] = []
    solved: List[Solved] = []
    segments: List[Tuple[float, str]] = []
    for call in parcel.calls:
        scale = ratio_of(call.unit, parcel.unit)
        if call.kind == "line":
            step, leg, found = call.distance * scale, call.distance * scale, Solved(0.0, call.distance, call.distance, 0.0)
        else:
            found = solve_curve(call)
            step, leg = found.chord * scale, found.arc * scale
            segments.append((call.radius * scale * call.radius * scale / 2 * (found.delta - math.sin(found.delta)), call.turn))
        solved.append(found)
        radians = math.radians(call.azimuth)
        north += step * math.cos(radians)
        east += step * math.sin(radians)
        perimeter += leg
        lengths.append(leg)
        points.append((east, north))
    signed = sum(points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1] for i in range(len(points))) / 2
    clockwise = signed < 0
    area = abs(signed) + sum(s if (turn == "right") == clockwise else -s for s, turn in segments)
    return Walk(points, lengths, solved, north, east, math.hypot(north, east), perimeter, area)
