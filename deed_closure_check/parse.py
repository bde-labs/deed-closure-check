from typing import Optional, Tuple

from .model import DEG, QUOTE, InputError

WORDS = {"north": 0.0, "east": 90.0, "south": 180.0, "west": 270.0}


def digits(text: str) -> bool:
    return text != "" and text.isascii() and text.isdigit()


def seconds_value(text: str) -> float:
    head, dot, tail = text.partition(".")
    if not digits(head) or (dot == "." and not digits(tail)) or len(head) > 2 or len(tail) > 6:
        raise ValueError("bad seconds")
    return float(text)


def split_dms(text: str) -> Tuple[str, str, Optional[str]]:
    if "-" in text:
        parts = text.split("-")
        if len(parts) not in (2, 3):
            raise ValueError("bad dash form")
        return parts[0], parts[1], parts[2] if len(parts) == 3 else None
    degrees, mark, rest = text.partition(DEG)
    minutes, tick, tail = rest.partition("'")
    if mark == "" or tick == "":
        raise ValueError("needs degrees and minutes")
    if tail == "":
        return degrees, minutes, None
    if not tail.endswith(QUOTE):
        raise ValueError("bad seconds mark")
    return degrees, minutes, tail[:-1]


def dms_degrees(text: str, limit: int) -> float:
    """Decimal degrees from 45-12-30.5 or 45 deg 12 min 30.5 sec marks; at most `limit` degrees."""
    degrees, minutes, seconds = split_dms(text.replace(" ", ""))
    if not digits(degrees) or not digits(minutes) or len(degrees) > 3 or len(minutes) > 2:
        raise ValueError("bad degrees or minutes")
    deg, minute = int(degrees), int(minutes)
    sec = seconds_value(seconds) if seconds is not None else 0.0
    if minute >= 60 or sec >= 60:
        raise ValueError("minutes and seconds must be under 60")
    value = deg + minute / 60 + sec / 3600
    if value > limit:
        raise ValueError("over %d degrees" % limit)
    return value


def bearing_azimuth(raw: str) -> float:
    """Azimuth in degrees clockwise from north; raises ValueError when the bearing cannot be read."""
    text = raw.strip()
    word = text.lower().replace("due ", "", 1).strip() if text.lower().startswith("due ") else text.lower()
    if word in WORDS:
        return WORDS[word]
    compact = text.replace(" ", "")
    if len(compact) < 3 or compact[0] not in "NS" or compact[-1] not in "EW":
        raise ValueError("needs N or S first and E or W last")
    angle = dms_degrees(compact[1:-1], 90)
    north, east = compact[0] == "N", compact[-1] == "E"
    if north:
        return angle if east else 360.0 - angle
    return 180.0 - angle if east else 180.0 + angle
