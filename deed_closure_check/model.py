from fractions import Fraction
from typing import Dict, List, NamedTuple, Optional, Tuple

MAX_FILE_BYTES = 200000
FT_INTL = Fraction(3048, 10000)
FT_US = Fraction(1200, 3937)
# unit name -> length in metres (exact)
UNITS: Dict[str, Fraction] = {"ft_intl": FT_INTL, "ft_us": FT_US, "ch": 66 * FT_US, "lk": Fraction(66, 100) * FT_US, "m": Fraction(1)}
SURVEY_UNITS = ("ft_us", "ch", "lk")
AREA_UNITS = ("ac", "sqft", "sqch")
ACRE_SQFT = 43560
DEG = chr(176)
QUOTE = chr(34)


class InputError(Exception):
    pass


class Call(NamedTuple):
    kind: str
    unit: str
    azimuth: float
    distance: float
    radius: float
    turn: str
    delta: Optional[float]
    arc: Optional[float]
    chord: Optional[float]
    tangent: Optional[float]


class Stated(NamedTuple):
    text: str
    value: float
    unit: str
    places: int


class Parcel(NamedTuple):
    parcel_id: str
    unit: str
    stated: Optional[Stated]
    calls: List[Call]


class Finding(NamedTuple):
    file: str
    parcel_id: str
    call: int
    check: str
    severity: str
    message: str


Row = Tuple[int, str, str, str]
Rows = List[Row]


def ratio_of(unit: str, other: str) -> float:
    return float(UNITS[unit] / UNITS[other])
