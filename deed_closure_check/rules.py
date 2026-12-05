import math
from typing import Optional, Set

from .geom import Walk, square_units_to_acres, walk
from .model import ACRE_SQFT, FT_INTL, SURVEY_UNITS, UNITS, Call, InputError, Parcel, Rows

BLM_COMBINED = 2828
BLM_COMPONENT = 4000
TOLERANCE = 0.01
FLOAT_REL_TOL = 1e-12
ULP_SLACK = 8
MAX_SLACK_RATIO = 1e-2
PPM = 50e-6


def exceeds_tolerance(actual: float, expected: float, tolerance: float) -> bool:
    ulp_slack = ULP_SLACK * math.ulp(max(abs(actual), abs(expected), tolerance))
    slack = min(MAX_SLACK_RATIO * tolerance, max(FLOAT_REL_TOL * tolerance, ulp_slack))
    return abs(actual - expected) > tolerance + slack


def signed(value: float) -> str:
    text = "%+.4f" % value
    return "+0.0000" if text in ("+0.0000", "-0.0000") else text


def ratio_text(perimeter: float, linear: float) -> str:
    if linear < 1e-9:
        return "exact"
    return "1:{:,}".format(int(round(perimeter / linear)))


def parse_profile(name: Optional[str]) -> Optional[int]:
    """None for no profile, 0 for blm-2009, else the N of ratio:N."""
    if name is None:
        return None
    if name == "blm-2009":
        return 0
    head, colon, tail = name.partition(":")
    if head == "ratio" and colon == ":" and tail.isascii() and tail.isdigit() and 0 < int(tail) <= 10000000:
        return int(tail)
    raise InputError("unknown profile %s (use blm-2009 or ratio:N)" % name)


def curve_rows(index: int, call: Call, walked: Walk) -> Rows:
    found = walked.solved[index - 1]
    rows: Rows = []
    for name, given, expected in (("arc", call.arc, found.arc), ("chord", call.chord, found.chord), ("tangent", call.tangent, found.tangent)):
        if given is not None and exceeds_tolerance(given, expected, TOLERANCE):
            rows.append((index, "curve", "error", "%s: expected %.4f, stated %.4f %s" % (name, expected, given, call.unit)))
    return rows


def alta_row(index: int, length: float, unit: str) -> Rows:
    feet = length * float(UNITS[unit] / FT_INTL)
    imperial, metric = 0.07 + feet * PPM, 0.02 / float(FT_INTL) + feet * PPM
    return [(index, "alta", "info", "ALTA/NSPS 2026 3.E.v allowance %.4f ft (0.07 ft + 50 ppm) or %.4f ft (0.02 m + 50 ppm)" % (imperial, metric))]


def stated_rows(parcel: Parcel, area: float) -> Rows:
    stated = parcel.stated
    if stated is None:
        return []
    acres = square_units_to_acres(area, parcel.unit)
    sqch = area * float((UNITS[parcel.unit] / UNITS["ch"]) ** 2)
    computed = {"ac": acres, "sqft": acres * ACRE_SQFT, "sqch": sqch}[stated.unit]
    diff = computed - stated.value
    limit = 0.5 * 10 ** (-stated.places)
    text = "stated %s %s, computed %.4f %s, difference %s %s" % (stated.text, stated.unit, computed, stated.unit, signed(diff), stated.unit)
    if exceeds_tolerance(computed, stated.value, limit):
        return [(0, "area", "warning", "%s (more than %s)" % (text, "%g" % limit))]
    return [(0, "area", "info", "within half a unit of the last stated digit: " + text)]


def profile_rows(profile: Optional[int], walked: Walk) -> Rows:
    if profile is None:
        return []
    total, linear = walked.perimeter, walked.linear
    checks = [("combined", linear, BLM_COMBINED if profile == 0 else profile)]
    name = "blm-2009" if profile == 0 else "ratio:%d" % profile
    if profile == 0:
        checks += [("latitude", abs(walked.d_north), BLM_COMPONENT), ("departure", abs(walked.d_east), BLM_COMPONENT)]
    rows: Rows = []
    for part, miss, limit in checks:
        if miss > 0 and total / miss < limit:
            rows.append((0, "closure", "warning", "%s misclosure ratio 1:%s is worse than 1:%d under profile %s" % (part, "{:,}".format(int(round(total / miss))), limit, name)))
    return rows


def check_parcel(parcel: Parcel, profile: Optional[int]) -> Rows:
    walked = walk(parcel)
    rows: Rows = []
    for index, call in enumerate(parcel.calls, 1):
        if call.kind == "curve":
            rows.extend(curve_rows(index, call, walked))
        rows.extend(alta_row(index, walked.lengths[index - 1] * float(UNITS[parcel.unit] / UNITS[call.unit]), call.unit))
    used: Set[str] = set(c.unit for c in parcel.calls)
    if "ft_intl" in used and any(u in used for u in SURVEY_UNITS):
        rows.append((0, "units", "warning", "the parcel mixes survey-foot or chain calls with ft_intl calls (%s)" % ", ".join(sorted(used))))
    rows.append((0, "closure", "info", "dN %s, dE %s, linear misclosure %.4f, perimeter %.4f %s, ratio %s" % (
        signed(walked.d_north), signed(walked.d_east), walked.linear, walked.perimeter, parcel.unit, ratio_text(walked.perimeter, walked.linear))))
    rows.extend(profile_rows(profile, walked))
    unit_name = "sq " + ("ch" if parcel.unit == "ch" else parcel.unit)
    rows.append((0, "area", "info", "area %.4f %s, %.4f ac" % (walked.area, unit_name, square_units_to_acres(walked.area, parcel.unit))))
    rows.extend(stated_rows(parcel, walked.area))
    return rows
