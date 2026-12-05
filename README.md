# deed-closure-check

Check made-up metes-and-bounds deed calls for curve geometry, closure, and area.

[![Checks](https://github.com/bde-labs/deed-closure-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/deed-closure-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing on your own files
uvx --from git+https://github.com/bde-labs/deed-closure-check deed-closure-check path/to/deed.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/deed-closure-check
deed-closure-check path/to/deed.json

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/deed-closure-check.git && cd deed-closure-check
python3 -B -m deed_closure_check samples/valid.json
```

The bundled sample exits 0. It prints one info block per parcel. The rectangle parcel and the summary are:

```
samples/valid.json:rectangle#1 alta info: ALTA/NSPS 2026 3.E.v allowance 0.0760 ft (0.07 ft + 50 ppm) or 0.0716 ft (0.02 m + 50 ppm)
samples/valid.json:rectangle#2 alta info: ALTA/NSPS 2026 3.E.v allowance 0.0805 ft (0.07 ft + 50 ppm) or 0.0761 ft (0.02 m + 50 ppm)
samples/valid.json:rectangle#3 alta info: ALTA/NSPS 2026 3.E.v allowance 0.0760 ft (0.07 ft + 50 ppm) or 0.0716 ft (0.02 m + 50 ppm)
samples/valid.json:rectangle#4 alta info: ALTA/NSPS 2026 3.E.v allowance 0.0805 ft (0.07 ft + 50 ppm) or 0.0761 ft (0.02 m + 50 ppm)
samples/valid.json:rectangle closure info: dN +0.0000, dE +0.0000, linear misclosure 0.0000, perimeter 661.0000 ft_intl, ratio exact
samples/valid.json:rectangle area info: area 25305.0000 sq ft_intl, 0.5809 ac
samples/valid.json:rectangle area info: within half a unit of the last stated digit: stated 0.58 ac, computed 0.5809 ac, difference +0.0009 ac
files: 1, parcels: 4, errors: 0, warnings: 0
```

An offline checker for made-up "metes and bounds" property descriptions. It reads every call (lines by bearing and distance, curves by radius, central angle, arc, chord and tangent), checks the curve geometry, walks the boundary and reports how far it misses closing, computes the area and compares it with the stated acreage, and warns about unit traps. Engineering demo on made-up parcels: not a survey and not legal advice. It only reads files.

```
python3 -B -m deed_closure_check [--json] [--profile NAME] FILE...
bash check
```

Each file is JSON `{"parcels": [...]}`. Distances and radii are decimal strings. Bearings are read strictly, with decimal seconds kept (`N 45` + degree sign + `12'30.5"` + ` E`, or the dash form `N45-12-30E`, or `North`, `South`, `East`, `West`, `Due North`); a call that cannot be read stops the run with exit 2 and names the call. Nothing is skipped.

## What it checks

1. **parse**: quadrant angle at most 90 degrees, minutes and seconds under 60.
2. **curve**: arc = R x delta, chord = 2R sin(delta/2), tangent = R tan(delta/2). A stated arc, chord or tangent more than 0.01 of the call's unit away from the computed value is an `error`. The central angle comes from `delta`, else from `chord`, else from `arc`. Closure uses the chord and the perimeter uses the arc.
3. **closure**: dN, dE, the linear misclosure, the perimeter and the ratio (`1:N`, or `exact`). With `--profile blm-2009` (combined 1/2828, each of latitude and departure 1/4000) or `--profile ratio:N`, a worse ratio is a `warning`, never an `error`.
4. **area** and **units**: Shoelace area of the chord polygon plus or minus the slice between each curve and its chord, in the parcel's unit and in acres; a `warning` when the stated area differs by more than half a unit of its last decimal place; a `warning` when survey-foot or chain calls are mixed with international-foot calls. Every leg prints, as `info`, the ALTA/NSPS 2026 section 3.E.v allowance two ways (0.07 ft + 50 ppm and 0.02 m + 50 ppm).

Units are exact: ft_intl = 0.3048 m, ft_us = 1200/3937 m, ch = 66 ft_us, lk = 0.66 ft_us, m.

Output is one line per finding, `<file>:<id>[#call] <check> <severity>: <message>`, then a summary. Exit 1 if any `error`, 0 otherwise, 2 for unreadable or invalid input.

## Limits

Not a survey or legal advice. A closing description says nothing about where the boundary really is. Closure is not the ALTA/NSPS Relative Positional Precision, which is not tested. A misclosure ratio cannot catch every typo: a bearing seconds value of 03 for 30 in one call still closes to about 1:41,906. Limits differ by state and survey class, and a BLM 2010 style memo cites 1/1810 and 1/2560, which is why the limit is a named profile; only `blm-2009` is shipped. Curves are limited to central angles under 180 degrees. Not covered: compass-rule or least-squares adjustment, map projections, free-text deeds, plotting, and tangent-curve inference.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/deed-closure-check/issues) or start a [discussion](https://github.com/bde-labs/deed-closure-check/discussions). Run `bash check` from the repository root to verify all tests offline.
