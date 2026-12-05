import io
import json
import os
import unittest
from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple, Union

from deed_closure_check.cli import main
from deed_closure_check.geom import Walk, square_units_to_acres, walk
from deed_closure_check.load import load_parcels
from deed_closure_check.model import DEG, QUOTE, UNITS
from deed_closure_check.parse import bearing_azimuth

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
NL = chr(10)
Doc = Dict[str, Any]


def sample(name: str) -> Doc:
    with open(os.path.join(SAMPLES, name), "r", encoding="utf-8") as handle:
        found: Doc = json.load(handle)
    return found


def line(bearing: str, distance: str, **extra: Any) -> Doc:
    call: Doc = {"type": "line", "bearing": bearing, "distance": distance}
    call.update(extra)
    return call


def rect(second: Optional[Doc] = None) -> List[Doc]:
    return [line("N45-12-30E", "120.50"), second or line("S44-47-30E", "210.00"), line("S45-12-30W", "120.50"), line("N44-47-30W", "210.00")]


def curve(**changes: Any) -> Doc:
    call: Doc = {"type": "curve", "turn": "right", "radius": "500.00", "chord": "210.00", "chord_bearing": "S44-47-30E"}
    call.update(changes)
    return call


def parcel(calls: List[Doc], unit: str = "ft_intl", pid: str = "P1", **extra: Any) -> Doc:
    doc: Doc = {"id": pid, "unit": unit, "calls": calls}
    doc.update(extra)
    return doc


def table_92(**extra: Any) -> Doc:
    courses = [("S86-46E", "3.20"), ("N33-00E", "2.20"), ("N48-30W", "3.50"), ("S61-15W", "2.90"), ("S16-30E", "2.70")]
    return parcel([line(b, d) for b, d in courses], "ch", **extra)


def table_93(**extra: Any) -> Doc:
    courses = [("S0-01E", "5.32"), ("S89-57E", "80.00"), ("North", "23.20"), ("S85-00W", "13.00"), ("S72-00W", "7.10"), ("S64-30W", "13.00"),
               ("S40-30W", "5.40"), ("S77-45W", "7.00"), ("N76-00W", "7.40"), ("S80-00W", "12.00"), ("S81-07W", "19.45")]
    return parcel([line(b, d) for b, d in courses], "ch", **extra)


def run(source: Union[Doc, str, bytes], *flags: str) -> Tuple[int, str, str]:
    if isinstance(source, dict):
        source = json.dumps(source if "parcels" in source else {"parcels": [source]})
    data = source if isinstance(source, bytes) else source.encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["t.json"], out, err, lambda path: data)
    return code, out.getvalue(), err.getvalue()


def walked(doc: Doc) -> Walk:
    return walk(load_parcels(json.dumps({"parcels": [doc]}))[0])


def rows(out: str, check: str, severity: Optional[str] = None, pid: str = "P1") -> List[str]:
    found = [r for r in out.split(NL) if r.startswith("t.json:%s" % pid) and (" %s " % check) in r]
    return [r for r in found if severity is None or (" %s: " % severity) in r]


class DeedClosureCheckTests(unittest.TestCase):
    def test_parse_reads_decimal_seconds(self) -> None:
        self.assertAlmostEqual(bearing_azimuth("N 45" + DEG + "12'30.5" + QUOTE + " E"), 45.2084722, places=6)
        self.assertAlmostEqual(bearing_azimuth("N 45" + DEG + "12'30" + QUOTE + " E"), 45.2083333, places=6)

    def test_parse_minutes_only_and_dash_forms(self) -> None:
        self.assertAlmostEqual(bearing_azimuth("S 16" + DEG + "30' E"), 163.5, places=9)
        self.assertAlmostEqual(bearing_azimuth("N45-12-30E"), 45.2083333, places=6)
        self.assertAlmostEqual(bearing_azimuth("N45-12E"), 45.2, places=9)

    def test_parse_quadrants_give_azimuths(self) -> None:
        self.assertAlmostEqual(bearing_azimuth("N10-00W"), 350.0, places=9)
        self.assertAlmostEqual(bearing_azimuth("S10-00W"), 190.0, places=9)
        self.assertAlmostEqual(bearing_azimuth("S10-00E"), 170.0, places=9)

    def test_parse_cardinal_words(self) -> None:
        self.assertEqual([bearing_azimuth(w) for w in ("North", "East", "South", "West", "Due North", "due west")], [0.0, 90.0, 180.0, 270.0, 0.0, 270.0])

    def test_unreadable_bearings_exit_two_naming_the_call(self) -> None:
        for text in ("N 91" + DEG + "00'00" + QUOTE + " E", "N 45" + DEG + "60'00" + QUOTE + " E", "45" + DEG + "12'30" + QUOTE + " E", "N 45 E", "N45-12-61E"):
            calls = rect()
            calls[1] = line(text, "210.00")
            code, out, err = run(parcel(calls))
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err.startswith("error: t.json: parcel P1 call 2: unreadable bearing %s" % text), err)

    def test_blm_table_9_2_closure_area_and_profile(self) -> None:
        w = walked(table_92())
        self.assertAlmostEqual(w.d_north, 0.0001, delta=0.00005)
        self.assertAlmostEqual(w.d_east, -0.0039, delta=0.00005)
        self.assertAlmostEqual(w.linear, 0.0039, delta=0.00005)
        self.assertAlmostEqual(w.perimeter / w.linear, 3718, delta=5)
        self.assertAlmostEqual(w.area, 14.165, delta=0.001)
        self.assertAlmostEqual(square_units_to_acres(w.area, "ch"), 1.4165, delta=0.0001)
        code, out, _ = run(table_92(stated_area={"value": "1.42", "unit": "ac"}), "--profile", "blm-2009")
        self.assertEqual(code, 0)
        self.assertIn("closure info: dN +0.0001, dE -0.0039, linear misclosure 0.0039, perimeter 14.5000 ch, ratio 1:3,718", rows(out, "closure", "info")[0])
        self.assertIn("departure misclosure ratio", rows(out, "closure", "warning")[0])
        self.assertEqual(len(rows(out, "closure", "warning")), 1)
        self.assertEqual(rows(out, "area", "warning"), [])

    def test_blm_table_9_3_closes_within_the_profile(self) -> None:
        w = walked(table_93())
        self.assertAlmostEqual(w.d_north, -0.0020, delta=0.00005)
        self.assertAlmostEqual(w.d_east, 0.0027, delta=0.00005)
        self.assertAlmostEqual(w.linear, 0.0033, delta=0.00005)
        self.assertAlmostEqual(w.perimeter, 192.87, places=6)
        self.assertAlmostEqual(w.perimeter / w.linear, 57678, delta=50)
        self.assertAlmostEqual(w.area, 1052.30, delta=0.01)
        code, out, _ = run(table_93(stated_area={"value": "105.23", "unit": "ac"}), "--profile", "blm-2009")
        self.assertEqual(code, 0)
        self.assertEqual(rows(out, "closure", "warning") + rows(out, "area", "warning"), [])

    def test_rectangle_closes_exactly(self) -> None:
        w = walked(parcel(rect()))
        self.assertAlmostEqual(w.linear, 0.0, delta=1e-9)
        self.assertAlmostEqual(w.area, 25305.00, delta=0.005)
        self.assertAlmostEqual(w.perimeter, 661.00, places=9)
        code, out, _ = run(parcel(rect(), stated_area={"value": "0.58", "unit": "ac"}))
        self.assertEqual(code, 0)
        self.assertIn("ratio exact", rows(out, "closure", "info")[0])
        self.assertIn("area 25305.0000 sq ft_intl, 0.5809 ac", rows(out, "area", "info")[0])

    def test_a_long_second_leg_misses_by_a_tenth(self) -> None:
        calls = rect(line("S44-47-30E", "210.10"))
        w = walked(parcel(calls))
        self.assertAlmostEqual(w.linear, 0.1000, delta=0.0001)
        self.assertAlmostEqual(w.perimeter / w.linear, 6611, delta=2)
        _, out, _ = run(parcel(calls), "--profile", "ratio:10000")
        self.assertIn("1:6,611", rows(out, "closure", "info")[0])
        self.assertEqual(len(rows(out, "closure", "warning")), 1)

    def test_a_seconds_typo_still_closes_to_a_good_ratio(self) -> None:
        calls = rect()
        calls[2] = line("S45-12-03W", "120.50")
        w = walked(parcel(calls))
        self.assertAlmostEqual(w.linear, 0.0158, delta=0.0001)
        self.assertAlmostEqual(w.perimeter / w.linear, 41906, delta=20)
        code, out, _ = run(parcel(calls), "--profile", "ratio:10000")
        self.assertEqual((code, rows(out, "closure", "warning")), (0, []))

    def test_curve_geometry_from_radius_and_chord(self) -> None:
        w = walked(parcel(rect(curve())))
        found = w.solved[1]
        self.assertAlmostEqual(found.delta * 180 / 3.141592653589793 * 3600, (24 * 60 + 14) * 60 + 40.94, delta=0.01)
        self.assertAlmostEqual(found.arc, 211.57, delta=0.005)
        self.assertAlmostEqual(found.tangent, 107.39, delta=0.005)
        self.assertAlmostEqual(w.perimeter, 662.57, delta=0.005)
        self.assertAlmostEqual(w.linear, 0.0, delta=1e-9)

    def test_curve_turn_changes_the_area(self) -> None:
        self.assertAlmostEqual(walked(parcel(rect(curve()))).area, 26869.42, delta=0.005)
        self.assertAlmostEqual(walked(parcel(rect(curve(turn="left")))).area, 23740.58, delta=0.005)
        code, out, _ = run(parcel(rect(curve()), stated_area={"value": "0.6168", "unit": "ac"}))
        self.assertEqual((code, rows(out, "area", "warning")), (0, []))

    def test_circular_segment_and_ccw_curve_areas_stay_positive(self) -> None:
        left_seg = parcel([
            curve(turn="left", radius="10", chord="10", chord_bearing="East"),
            line("West", "5"),
            line("West", "5"),
        ], stated_area={"value": "9.0586", "unit": "sqft"})
        w_left = walked(left_seg)
        self.assertAlmostEqual(w_left.area, 9.0586, delta=0.0001)
        code, out, _ = run(left_seg)
        self.assertEqual((code, rows(out, "area", "warning")), (0, []))
        self.assertIn("area 9.0586 sq ft_intl", rows(out, "area", "info")[0])

        right_seg = parcel([
            curve(turn="right", radius="10", chord="10", chord_bearing="East"),
            line("West", "5"),
            line("West", "5"),
        ])
        self.assertAlmostEqual(walked(right_seg).area, 9.0586, delta=0.0001)

        # Non-self-intersecting crescent: CCW chord triangle (+2.5) inside a right-turning curve (-9.0586) -> area 6.5586
        crescent = parcel([
            curve(turn="right", radius="10", chord="10", chord_bearing="East"),
            line("N84-17-21.86W", "5.0249"),
            line("S84-17-21.86W", "5.0249"),
        ])
        self.assertAlmostEqual(walked(crescent).area, 6.5586, delta=0.001)

        # CCW square (100x100) with a left-turning curve bulges outward (+), right-turning bulges inward (-)
        ccw_left = parcel([
            curve(turn="left", radius="100", chord="100", chord_bearing="East"),
            line("North", "100"),
            line("West", "100"),
            line("South", "100"),
        ])
        ccw_right = parcel([
            curve(turn="right", radius="100", chord="100", chord_bearing="East"),
            line("North", "100"),
            line("West", "100"),
            line("South", "100"),
        ])
        self.assertAlmostEqual(walked(ccw_left).area, 10000.0 + 905.8607, delta=0.01)
        self.assertAlmostEqual(walked(ccw_right).area, 10000.0 - 905.8607, delta=0.01)

    def test_curve_stated_arc_that_disagrees_is_an_error(self) -> None:
        code, out, _ = run(parcel(rect(curve(arc="215.00"))))
        self.assertEqual(code, 1)
        self.assertEqual(rows(out, "curve", "error")[0], "t.json:P1#2 curve error: arc: expected 211.5750, stated 215.0000 ft_intl")
        self.assertEqual(run(parcel(rect(curve(arc="211.57", tangent="107.39"))))[0], 0)

    def test_curve_can_start_from_delta_or_arc(self) -> None:
        by_arc = walked(parcel(rect(curve(chord=None, arc="211.575"))))
        by_delta = walked(parcel(rect(curve(chord=None, delta="24-14-40.94"))))
        self.assertAlmostEqual(by_arc.solved[1].chord, 210.0, delta=0.001)
        self.assertAlmostEqual(by_delta.solved[1].chord, 210.0, delta=0.001)

    def test_survey_foot_against_international_foot(self) -> None:
        converted = float(Fraction(2600000) * UNITS["ft_us"] / UNITS["ft_intl"])
        self.assertAlmostEqual(converted - 2600000, 5.2000, delta=0.0001)

    def test_acre_in_each_foot_differs_by_four_millionths(self) -> None:
        ratio = float((UNITS["ft_us"] / UNITS["ft_intl"]) ** 2) - 1
        self.assertAlmostEqual(ratio, 4.000012e-6, delta=1e-11)

    def test_chain_is_sixty_six_survey_feet(self) -> None:
        self.assertEqual(UNITS["ch"], 66 * UNITS["ft_us"])
        self.assertEqual(UNITS["lk"] * 100, UNITS["ch"])
        self.assertAlmostEqual(square_units_to_acres(10.0, "ch"), 1.0, places=12)

    def test_a_parcel_mixing_chains_and_international_feet_warns(self) -> None:
        calls = rect()
        calls[0] = line("N45-12-30E", "1.8258", unit="ch")
        code, out, _ = run(parcel(calls))
        self.assertEqual(code, 0)
        self.assertIn("mixes survey-foot or chain calls with ft_intl calls (ch, ft_intl)", rows(out, "units", "warning")[0])
        self.assertEqual(rows(run(parcel(rect()))[1], "units"), [])

    def test_alta_allowance_for_a_120_foot_leg(self) -> None:
        _, out, _ = run(parcel(rect()))
        first = rows(out, "alta", "info")[0]
        self.assertIn("0.0760 ft (0.07 ft + 50 ppm) or 0.0716 ft (0.02 m + 50 ppm)", first)
        self.assertEqual(len(rows(out, "alta", "info")), 4)

    def test_stated_area_that_is_off_warns(self) -> None:
        code, out, _ = run(parcel(rect(), stated_area={"value": "0.57", "unit": "ac"}))
        self.assertEqual(code, 0)
        self.assertIn("stated 0.57 ac, computed 0.5809 ac, difference +0.0109 ac (more than 0.005)", rows(out, "area", "warning")[0])
        self.assertEqual(rows(run(parcel(rect(), stated_area={"value": "25305", "unit": "sqft"}))[1], "area", "warning"), [])

    def test_tolerance_boundaries_tolerate_floating_point_roundoff(self) -> None:
        at_tangent_hi = parcel(rect(curve(radius="100", chord=None, delta="90-00", tangent="100.01")))
        code, out, _ = run(at_tangent_hi)
        self.assertEqual((code, rows(out, "curve", "error")), (0, []))

        at_tangent_lo = parcel(rect(curve(radius="100", chord=None, delta="90-00", tangent="99.99")))
        code_lo, out_lo, _ = run(at_tangent_lo)
        self.assertEqual((code_lo, rows(out_lo, "curve", "error")), (0, []))

        over_tangent = parcel(rect(curve(radius="100", chord=None, delta="90-00", tangent="100.0101")))
        code_over, out_over, _ = run(over_tangent)
        self.assertEqual(code_over, 1)
        self.assertEqual(len(rows(out_over, "curve", "error")), 1)

        boundary_rect = [
            line("North", "100.005"),
            line("East", "100"),
            line("South", "100.005"),
            line("West", "100"),
        ]
        code_area, out_area, _ = run(parcel(boundary_rect, stated_area={"value": "10000", "unit": "sqft"}))
        self.assertEqual((code_area, rows(out_area, "area", "warning")), (0, []))

        over_rect = [
            line("North", "100.0051"),
            line("East", "100"),
            line("South", "100.0051"),
            line("West", "100"),
        ]
        code_area_over, out_area_over, _ = run(parcel(over_rect, stated_area={"value": "10000", "unit": "sqft"}))
        self.assertEqual(code_area_over, 0)
        self.assertEqual(len(rows(out_area_over, "area", "warning")), 1)

        large_rect = [
            line("North", "3000"),
            line("East", "3000"),
            line("South", "3000"),
            line("West", "3000"),
        ]
        code_large_over, out_large_over, _ = run(parcel(large_rect, stated_area={"value": "8999999.999999", "unit": "sqft"}))
        self.assertEqual(code_large_over, 0)
        self.assertEqual(len(rows(out_large_over, "area", "warning")), 1)

        code_large_at, out_large_at, _ = run(parcel(large_rect, stated_area={"value": "9000000.000000", "unit": "sqft"}))
        self.assertEqual((code_large_at, rows(out_large_at, "area", "warning")), (0, []))

    def test_stated_square_chains_uses_declared_survey_chain_length(self) -> None:
        square_ft_intl = [
            line("North", "100"),
            line("East", "100"),
            line("South", "100"),
            line("West", "100"),
        ]
        # 100x100 ft_intl = 10000 * (FT_INTL / (66 * FT_US))^2 = 2.295674931... sqch
        code, out, _ = run(parcel(square_ft_intl, unit="ft_intl", stated_area={"value": "2.295675", "unit": "sqch"}))
        self.assertEqual((code, rows(out, "area", "warning")), (0, []))
        # International-foot acres * 10 would be 2.295684 sqch, which is outside 0.5e-6 of 2.295674931.
        code_bad, out_bad, _ = run(parcel(square_ft_intl, unit="ft_intl", stated_area={"value": "2.295684", "unit": "sqch"}))
        self.assertEqual(code_bad, 0)
        self.assertEqual(len(rows(out_bad, "area", "warning")), 1)

        square_m = [
            line("North", "100", unit="m"),
            line("East", "100", unit="m"),
            line("South", "100", unit="m"),
            line("West", "100", unit="m"),
        ]
        # 100x100 m = 10000 / (66 * 1200 / 3937)^2 = 24.710439304... sqch
        code_m, out_m, _ = run(parcel(square_m, unit="m", stated_area={"value": "24.710439", "unit": "sqch"}))
        self.assertEqual((code_m, rows(out_m, "area", "warning")), (0, []))

    def test_valid_sample_exits_zero_without_errors(self) -> None:
        code, out, _ = run(sample("valid.json"))
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("files: 1, parcels: 4, errors: 0, warnings: 0" + NL))
        self.assertEqual(rows(out, "closure", "info", "blm-table-9-3")[0].split("ratio ")[1], "1:57,678")

    def test_bad_sample_exits_one(self) -> None:
        code, out, _ = run(sample("bad.json"))
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("files: 1, parcels: 1, errors: 1, warnings: 0" + NL))

    def test_json_output_has_summary_and_findings(self) -> None:
        code, out, _ = run(sample("bad.json"), "--json")
        doc = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(doc["summary"], "files: 1, parcels: 1, errors: 1, warnings: 0")
        self.assertEqual(set(doc["findings"][0]), {"file", "id", "call", "check", "severity", "message"})
        self.assertEqual(doc["findings"][0]["call"], 1)

    def test_invalid_inputs_exit_two(self) -> None:
        zero = rect()
        zero[1] = line("S44-47-30E", "0")
        bad_unit = parcel(rect(), unit="furlong")
        missing = parcel(rect())
        del missing["calls"]
        thin = rect(curve(chord=None))
        quadrant = rect(line("N 91" + DEG + "00'00" + QUOTE + " E", "210.00"))
        cases: List[Tuple[Union[Doc, str], str]] = [
            ("{not json", "invalid JSON"), (parcel(zero), "distance must be above zero"), (bad_unit, "unit must be one of ft_intl, ft_us, ch, lk, m"),
            (missing, "parcel P1 is missing calls"), (parcel(thin), "parcel P1 call 2: a curve needs delta, arc or chord"),
            (parcel(rect(curve(radius="0"))), "radius must be above zero"), (parcel(quadrant), "unreadable bearing"),
            (parcel(rect(curve(chord="1000.00"))), "a curve chord must be shorter than twice the radius"),
            (parcel(rect(), stated_area={"value": "0.58", "unit": "acres"}), "stated_area unit must be one of ac, sqft, sqch"),
            (parcel(rect(curve(turn="up"))), "turn must be one of right, left"), (parcel(rect(curve(delta="190-00-00"))), "unreadable delta"),
        ]
        for source, text in cases:
            code, out, err = run(source)
            self.assertEqual((code, out), (2, ""), text)
            self.assertIn(text, err)
            self.assertTrue(err.startswith("error: t.json: "))

    def test_float_nan_nesting_and_duplicate_ids_exit_two(self) -> None:
        self.assertIn("fraction or exponent", run('{"parcels": [{"id": 1.5}]}')[2])
        self.assertIn("invalid JSON constant", run('{"parcels": [NaN]}')[2])
        self.assertIn("invalid JSON", run("[" * 5000)[2])
        code, out, err = run({"parcels": [parcel(rect(), pid="A"), parcel(rect(), pid="A")]})
        self.assertEqual((code, out), (2, ""))
        self.assertIn("parcel ids must be unique", err)

    def test_empty_bad_utf8_and_oversized_files_exit_two(self) -> None:
        self.assertIn("the file is empty", run("   ")[2])
        self.assertIn("not valid UTF-8", run(bytes([255, 254, 0]))[2])
        self.assertIn("over 200000 bytes", run(b" " * 200001)[2])

    def test_usage_errors_and_profiles(self) -> None:
        usage = "error: expected [--json] [--profile NAME] FILE..." + NL
        for argv in ([], ["--json"], ["--nope", "x.json"], ["--profile"], ["--profile", "blm-2009"], ["--profile", "blm-2009", "--profile", "blm-2009", "x.json"]):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(main(argv, out, err, lambda path: b""), 2)
            self.assertEqual((out.getvalue(), err.getvalue()), ("", usage))
        for name in ("blm-2010", "ratio:", "ratio:0", "ratio:x"):
            code, out, err = run(parcel(rect()), "--profile", name)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("unknown profile %s (use blm-2009 or ratio:N)" % name, err)

    def test_two_files_report_in_order(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        data = {"a.json": json.dumps({"parcels": [parcel(rect(), pid="A")]}).encode(), "b.json": json.dumps({"parcels": [parcel(rect(curve(arc="215.00")), pid="B")]}).encode()}
        code = main(["a.json", "b.json"], out, err, lambda path: data[path])
        lines = out.getvalue().split(NL)
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("a.json:A#1 alta info"))
        self.assertEqual(lines[-2], "files: 2, parcels: 2, errors: 1, warnings: 0")
        self.assertTrue(any(line_.startswith("b.json:B#2 curve error") for line_ in lines))


if __name__ == "__main__":
    unittest.main()
