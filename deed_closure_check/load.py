import json
import math
from decimal import Decimal
from typing import Any, List, NoReturn, Optional, Tuple

from .model import AREA_UNITS, UNITS, Call, InputError, Parcel, Stated
from .parse import bearing_azimuth, dms_degrees


def refuse_constant(name: str) -> NoReturn:
    raise InputError("invalid JSON constant")


def refuse_float(text: str) -> NoReturn:
    raise InputError("a number with a fraction or exponent is not allowed; distances are strings")


def parse_json(text: str) -> Any:
    try:
        return json.loads(text, parse_constant=refuse_constant, parse_float=refuse_float)
    except (ValueError, RecursionError):
        raise InputError("invalid JSON")


def need(node: Any, key: str, where: str) -> Any:
    if not isinstance(node, dict):
        raise InputError("%s must be an object" % where)
    if key not in node:
        raise InputError("%s is missing %s" % (where, key))
    return node[key]


def choice(value: Any, name: str, allowed: Tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise InputError("%s must be one of %s" % (name, ", ".join(allowed)))
    return value


def positive(value: Any, name: str, places: int = 4) -> Decimal:
    if not isinstance(value, str) or value == "":
        raise InputError("%s must be a positive string such as 120.50" % name)
    head, dot, tail = value.partition(".")
    if head == "" or (dot == "." and tail == "") or not (head + tail).isascii() or not (head + tail).isdigit() or "." in tail:
        raise InputError("%s must be a positive string such as 120.50" % name)
    if len(head) > 7 or len(tail) > places:
        raise InputError("%s has too many digits" % name)
    if Decimal(value) <= 0:
        raise InputError("%s must be above zero" % name)
    return Decimal(value)


def bearing(node: Any, key: str, where: str) -> float:
    raw = need(node, key, where)
    if not isinstance(raw, str):
        raise InputError("%s %s must be a string" % (where, key))
    try:
        return bearing_azimuth(raw)
    except ValueError as problem:
        raise InputError("%s: unreadable %s %s (%s)" % (where, key, raw, problem))


def optional_length(node: Any, key: str) -> Optional[float]:
    if node.get(key) is None:
        return None
    return float(positive(node[key], key))


def load_call(node: Any, default_unit: str, where: str) -> Call:
    kind = choice(need(node, "type", where), "type", ("line", "curve"))
    unit = choice(node["unit"], "unit", tuple(UNITS)) if node.get("unit") is not None else default_unit
    if kind == "line":
        return Call(kind, unit, bearing(node, "bearing", where), float(positive(need(node, "distance", where), "distance")), 0.0, "", None, None, None, None)
    radius = float(positive(need(node, "radius", where), "radius"))
    turn = choice(need(node, "turn", where), "turn", ("right", "left"))
    azimuth = bearing(node, "chord_bearing", where)
    delta: Optional[float] = None
    if node.get("delta") is not None:
        raw = node["delta"]
        try:
            degrees = dms_degrees(raw, 180) if isinstance(raw, str) else -1.0
        except ValueError as problem:
            raise InputError("%s: unreadable delta %s (%s)" % (where, raw, problem))
        if degrees <= 0 or degrees >= 180:
            raise InputError("%s: delta must be above 0 and under 180 degrees" % where)
        delta = math.radians(degrees)
    arc, chord, tangent = optional_length(node, "arc"), optional_length(node, "chord"), optional_length(node, "tangent")
    if delta is None and arc is None and chord is None:
        raise InputError("%s: a curve needs delta, arc or chord" % where)
    return Call(kind, unit, azimuth, 0.0, radius, turn, delta, arc, chord, tangent)


def load_stated(node: Any, where: str) -> Optional[Stated]:
    if node.get("stated_area") is None:
        return None
    value = need(node["stated_area"], "value", where + " stated_area")
    unit = choice(need(node["stated_area"], "unit", where + " stated_area"), "stated_area unit", AREA_UNITS)
    number = positive(value, "stated_area value", 6)
    return Stated(value, float(number), unit, len(value.partition(".")[2]))


def load_parcel(node: Any, index: int) -> Parcel:
    where = "parcel %d" % (index + 1)
    parcel_id = need(node, "id", where)
    if not isinstance(parcel_id, str) or parcel_id == "" or len(parcel_id) > 40 or not parcel_id.isprintable() or " " in parcel_id:
        raise InputError("%s id must be a short word without spaces" % where)
    where = "parcel " + parcel_id
    unit = choice(need(node, "unit", where), "unit", tuple(UNITS))
    items = need(node, "calls", where)
    if not isinstance(items, list) or not 3 <= len(items) <= 200:
        raise InputError("%s calls must be a list of 3 to 200 calls" % where)
    calls = [load_call(item, unit, "%s call %d" % (where, i + 1)) for i, item in enumerate(items)]
    return Parcel(parcel_id, unit, load_stated(node, where), calls)


def load_parcels(text: str) -> List[Parcel]:
    items = need(parse_json(text), "parcels", "the file")
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise InputError("parcels must be a list of 1 to 100 entries")
    found = [load_parcel(item, i) for i, item in enumerate(items)]
    if len(set(p.parcel_id for p in found)) != len(found):
        raise InputError("parcel ids must be unique")
    return found
