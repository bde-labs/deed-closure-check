import json
import sys
from typing import Callable, List, NamedTuple, Optional, TextIO

from .load import load_parcels
from .model import MAX_FILE_BYTES, Finding, InputError
from .rules import check_parcel, parse_profile

USAGE = "expected [--json] [--profile NAME] FILE..."
Reader = Callable[[str], bytes]
NL = chr(10)


class Options(NamedTuple):
    as_json: bool
    profile: Optional[str]
    files: List[str]


def read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise InputError("cannot read the file")


def parse_args(argv: List[str]) -> Options:
    as_json = False
    profile: Optional[str] = None
    files: List[str] = []
    items = list(argv)
    while items:
        arg = items.pop(0)
        if arg == "--json" and not as_json:
            as_json = True
        elif arg == "--profile" and profile is None and items:
            profile = items.pop(0)
        elif arg.startswith("--"):
            raise InputError(USAGE)
        else:
            files.append(arg)
    if not files:
        raise InputError(USAGE)
    return Options(as_json, profile, files)


def decode(raw: bytes) -> str:
    if len(raw) > MAX_FILE_BYTES:
        raise InputError("the file is over %d bytes" % MAX_FILE_BYTES)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the file is not valid UTF-8")
    text = text[1:] if text.startswith(chr(0xFEFF)) else text
    if text.strip() == "":
        raise InputError("the file is empty")
    return text


def label(f: Finding) -> str:
    return "%s:%s%s %s %s: %s" % (f.file, f.parcel_id, "#%d" % f.call if f.call else "", f.check, f.severity, f.message)


def main(argv: List[str], out: Optional[TextIO] = None, err: Optional[TextIO] = None, reader: Reader = read_file) -> int:
    out = out if out is not None else sys.stdout
    err = err if err is not None else sys.stderr
    current = ""
    found: List[Finding] = []
    count = 0
    try:
        options = parse_args(argv)
        profile = parse_profile(options.profile)
        for path in options.files:
            current = path
            for parcel in load_parcels(decode(reader(path))):
                count += 1
                found.extend(Finding(path, parcel.parcel_id, n, c, s, m) for n, c, s, m in check_parcel(parcel, profile))
    except InputError as problem:
        err.write("error: %s%s%s" % (current + ": " if current else "", problem, NL))
        return 2
    errors = sum(1 for f in found if f.severity == "error")
    warnings = sum(1 for f in found if f.severity == "warning")
    line = "files: %d, parcels: %d, errors: %d, warnings: %d" % (len(options.files), count, errors, warnings)
    if options.as_json:
        rows = [{"file": f.file, "id": f.parcel_id, "call": f.call, "check": f.check, "severity": f.severity, "message": f.message} for f in found]
        out.write(json.dumps({"summary": line, "findings": rows}, indent=2) + NL)
    else:
        out.write("".join(label(f) + NL for f in found) + line + NL)
    return 1 if errors else 0


def main_cli() -> int:
    return main(sys.argv[1:])
