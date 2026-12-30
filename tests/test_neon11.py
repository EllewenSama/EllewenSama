"""Ağ bağlantısı istemeyen takvim ve çizim testleri."""
import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import neon11 as app
from neon11_svg import PALETTE, calendar, render

TODAY = date(2026, 12, 30)
DAYS = {TODAY - timedelta(days=offset): 0 for offset in range(368)}
DAYS[TODAY] = 4


class CalendarTests(unittest.TestCase):
    def test_profile(self):
        html = '<span data-level="4"></span>' + ''.join(
            f'<td data-level="{level}" data-date="{day}"></td>' for day, level in DAYS.items())
        self.assertEqual(app.from_html(html, TODAY), DAYS)

    def test_api(self):
        series = [{"date": str(d), "contributionLevel": app.LEVELS[i]} for d, i in sorted(DAYS.items())]
        weeks = [{"contributionDays": series[n:n+7]} for n in range(0, len(series), 7)]
        body = {"data": {"user": {"contributionsCollection": {"contributionCalendar": {"weeks": weeks}}}}}
        self.assertEqual(app.from_graphql(json.dumps(body), TODAY), DAYS)
        with self.assertRaises(ValueError):
            app.from_graphql('{"errors": [{}]}', TODAY)

    def test_bad_data(self):
        rows = [(str(day), level) for day, level in DAYS.items()]
        for sample in ([], rows[2:90], rows[:7]+rows[8:], rows + rows[:1],
                       rows[:-1] + [(rows[-1][0], 5)]):
            with self.assertRaises(ValueError):
                app.validated(sample, TODAY)
        with self.assertRaises(ValueError):
            app.validated(rows, TODAY + timedelta(days=4))

    def test_last_good_file(self):
        with TemporaryDirectory() as folder:
            old = Path(folder) / "neon-11.svg"
            old.write_bytes(b"ok")
            with patch.object(app, "fetch", side_effect=RuntimeError), self.assertRaises(RuntimeError):
                app.generate(old)
            self.assertEqual(old.read_bytes(), b"ok")

    def test_origin(self):
        edges = ((24, 80), (856, 80))
        self.assertEqual(calendar(DAYS)[1], edges)
        empty = dict.fromkeys(DAYS, 0)
        self.assertEqual(calendar(empty)[1], edges)
        empty[TODAY - timedelta(days=6)] = 3
        self.assertEqual(calendar(empty)[1], edges)

    def test_leap_year_and_short_week(self):
        start = date(2023, 12, 31)
        long_year = {start + timedelta(days=i): i % 5 for i in range(372)}
        svg = ET.fromstring(render(long_year))
        rects = svg.findall(".//*[@id='grid']/{*}rect")
        self.assertEqual(len(rects), 372)
        self.assertEqual({r.get("fill") for r in rects}, set(PALETTE))
        self.assertTrue(all(0 <= float(r.get("x")) <= 868 for r in rects))

    def test_standalone_loop(self):
        svg = render(DAYS)
        tree = ET.fromstring(svg)
        self.assertEqual(svg, render(dict(reversed(list(DAYS.items())))))
        self.assertEqual(len(tree.findall(".//*[@id='grid']/{*}rect")), len(DAYS))
        self.assertEqual(len(tree.findall(".//*[@id='ink']/{*}path")), 2)
        self.assertIn("prefers-reduced-motion:reduce", svg)
        ids = {e.get("id") for e in tree.iter() if e.get("id")}
        for element in tree.iter():
            tag = element.tag.split("}")[-1]
            self.assertNotIn(tag, ("image", "text", "script", "foreignObject"))
            if tag == "use":
                ref = element.attrib["{http://www.w3.org/1999/xlink}href"]
                self.assertTrue(ref.startswith("#") and ref[1:] in ids)
            if tag in ("animate", "animateMotion", "animateTransform"):
                self.assertEqual(element.get("repeatCount"), "indefinite")
                self.assertEqual(element.get("dur"), "10s")
                times = list(map(float, element.get("keyTimes").split(";")))
                self.assertEqual(times, sorted(set(times)))
                self.assertEqual((times[0], times[-1]), (0, 1))
                values = element.get("values") or element.get("keyPoints")
                self.assertEqual(len(times), len(values.split(";")))
                if element.get("calcMode") == "spline":
                    self.assertEqual(len(times)-1, len(element.get("keySplines").split(";")))



class ChoreographyTests(unittest.TestCase):
    def setUp(self):
        self.svg = render(DAYS)
        self.tree = ET.fromstring(self.svg)

    def by_id(self, name):
        tag = self.tree.find(f".//*[@id='{name}']")
        self.assertIsNotNone(tag)
        return tag

    def test_valid_edges_every_weekday(self):
        for end_row in range(7):
            start = date(2025, 12, 28)
            sample = {start + timedelta(days=i): 0 for i in range(365+end_row)}
            grid, pair = calendar(sample)
            actual = ET.fromstring("<g>"+grid+"</g>")
            coords = {(float(r.get("x"))+6, float(r.get("y"))+6) for r in actual}
            self.assertEqual(len(coords), len(sample))
            self.assertEqual(pair[0][0], 24)
            self.assertEqual(pair[1][0], 856)
            self.assertEqual(pair[0][1], pair[1][1])
            self.assertTrue(set(pair).issubset(coords))
            self.assertTrue(all(r.get("fill") == PALETTE[0] for r in actual))

    def test_only_real_levels(self):
        sample = {d: i % 5 for i, d in enumerate(sorted(DAYS))}
        saved = sample.copy()
        tree = ET.fromstring(render(sample))
        grid = tree.find(".//*[@id='grid']")
        self.assertEqual([r.get("fill") for r in grid], [PALETTE[v] for v in saved.values()])
        self.assertEqual(sample, saved)
        self.assertFalse(list(grid.iterfind(".//{*}animate")))

    def test_mirrored_entry_curves(self):
        import re
        paths = [self.by_id(i).find("{*}animateMotion") for i in ("left","right")]
        points = [[float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path.get("path"))]
                  for path in paths]
        self.assertEqual(len(points[0]), len(points[1]))
        for index, (a, b) in enumerate(zip(*points)):
            if index % 2 == 0:
                self.assertAlmostEqual(a+b, 880)
            else:
                self.assertAlmostEqual(a, b)
        self.assertNotEqual(points[0][-2], points[1][-2])
        for attr in ("keyPoints", "keySplines", "keyTimes"):
            self.assertEqual(paths[0].get(attr), paths[1].get(attr))

    def test_draw_and_return(self):
        dash = self.by_id("ink").find("{*}animate")
        for name in ("left", "right"):
            arm = self.by_id(name)
            motion = arm.find("{*}g/{*}animateMotion")
            self.assertEqual(motion.get("keyTimes"), dash.get("keyTimes"))
            self.assertEqual(motion.get("keySplines"), dash.get("keySplines"))
            pos = list(map(float, motion.get("keyPoints").split(";")))
            offsets = list(map(float, dash.get("values").split(";")))
            for point, offset in zip(pos, offsets):
                self.assertAlmostEqual(100*(1-point), offset)
            for segment in arm.iterfind(".//{*}animateMotion"):
                times = list(map(float, segment.get("keyTimes").split(";")))
                points = list(map(float, segment.get("keyPoints").split(";")))
                self.assertEqual(points, points[::-1])
                self.assertEqual((points[0], max(points), points[-1]), (0, 1, 0))
                for a, b in zip(times, reversed(times)):
                    self.assertAlmostEqual(a+b, 1)
                curves = [tuple(map(float, v.split())) for v in segment.get("keySplines").split(";")]
                for (a,b,c,d), (p,q,r,s) in zip(curves, reversed(curves)):
                    for total in (a+r, b+s, c+p, d+q):
                        self.assertAlmostEqual(total, 1)

    def test_joint_pulse_and_fade(self):
        hold = self.by_id("wave").find("{*}animateTransform").get("keyTimes").split(";")[1:-1]
        stroke = self.by_id("ink").find("{*}animate")
        times = stroke.get("keyTimes").split(";")
        values = stroke.get("values").split(";")
        self.assertEqual(hold, [t for t, v in zip(times, values) if v == "0"])
        self.assertGreater(float(hold[1])-float(hold[0]), .1)
        for name in ("lights", "digits", "pulse"):
            envelope = self.by_id(name).find("{*}animate")
            self.assertEqual(envelope.get("attributeName"), "opacity")
            opacity = list(map(float, envelope.get("values").split(";")))
            self.assertEqual((opacity[0], opacity[-1]), (0, 0))
        self.assertEqual(len(self.by_id("digits").findall("{*}animate")), 1)

    def test_thinner_neon(self):
        for name, old in (("tube", 7.5), ("band", 5.2), ("core", 2.7)):
            uses = self.tree.findall(f".//*[@class='{name}']")
            self.assertEqual(len(uses), 2)
            for layer in uses:
                self.assertAlmostEqual(float(layer.get("stroke-width")), old * .6)
        for ring, old in zip(self.by_id("point"), (30, 6.3, 4.2)):
            self.assertAlmostEqual(float(ring.get("r")), old * .6)
        self.assertLess(float(self.by_id("wide")[0].get("stdDeviation")), 13)
        self.assertLess(float(self.by_id("soft")[0].get("stdDeviation")), 4.5)

    def test_theme_and_motion_targets(self):
        self.assertIn("prefers-color-scheme:light", self.svg)
        for theme in ("dark", "light"):
            self.by_id(f"gh-{theme}-mode-only")
            self.assertEqual(self.by_id(f"still-{theme}").get("class"), "static")
        self.assertTrue(len(self.svg.encode("utf-8")) < 48000)


if __name__ == "__main__":
    unittest.main()
