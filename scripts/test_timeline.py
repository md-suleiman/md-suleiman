"""Check the timeline against the profile's actual bundled snapshot."""

import json
from datetime import date, timedelta
import unittest
from xml.etree import ElementTree as ET

from svg import ROOT
from timeline import VARIANTS, dates, layout, month_groups, stellar_size, timeline


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "data/profile.json").read_bytes()
        self.data = json.loads(self.raw)

    def test_all_dates_and_variants(self):
        entries = dates(self.data)
        self.assertEqual(len(entries), 365)
        self.assertEqual(entries[-1][0].isoformat(), self.data["through"])
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        main, disclosure = readme.split("<details>")
        hidden, footer = disclosure.split("</details>")
        self.assertNotIn("/pacman/", main + footer)
        self.assertEqual(hidden.count("/pacman/"), 4)
        self.assertNotIn("/arcade/", readme)
        self.assertIn("Contribution arcade", hidden)
        self.assertIn("Achievement unlocked: curiosity.", hidden)
        self.assertNotIn("<a ", hidden)
        self.assertNotIn("/preview/", readme)
        self.assertEqual(len(VARIANTS), 4)
        for name, (light, compact) in VARIANTS.items():
            with self.subTest(name=name):
                self.assertIn("/galaxy/" + name.removeprefix("galaxy-"), readme)
                image = timeline(self.raw, light, compact)
                self.assertIs(image, timeline(self.raw, light, compact))
                xml = ET.fromstring(image)
                self.assertNotIn(b"<script", image)
                self.assertIn(b"prefers-reduced-motion", image)
                for node in xml.iter():
                    self.assertTrue(
                        node.get("href", "#").startswith(
                            ("#", "data:image/webp;base64,")
                        )
                    )
                record = json.loads(xml.find("{*}metadata").text)
                self.assertEqual(record, {key: self.data[key] for key in record})
                self.assertEqual(record["daily_counts"], self.data["daily_counts"])
                active = xml.findall(".//*[@data-date]")
                self.assertEqual(
                    [
                        (node.get("data-date"), int(node.get("data-count")))
                        for node in active
                    ],
                    [(str(d), n) for d, n in entries if n],
                )
                points = layout(compact)
                self.assertEqual(len(set(points.xy)), 365)
                self.assertEqual(sorted(set(points.times)), points.times)
                dim = xml.find(".//*[@id='quiet']")
                self.assertEqual(
                    (dim.get("d").count("M") if dim is not None else 0) + len(active),
                    365,
                )
                labels = [n.text for n in xml.iter("{http://www.w3.org/2000/svg}text")]
                legend = xml.find(".//*[@id='legend']")
                x, y = map(float, legend.get("transform").split(")")[0].split("(")[1].split())
                self.assertGreater(x, points.w / 2)
                self.assertGreater(y - 16, max(py for _, py in points.xy))
                self.assertGreaterEqual(points.h - y, 20)
                current = self.data["through"] == self.data["as_of_date"]
                self.assertEqual(
                    [t.text for t in legend.findall(".//{*}text")],
                    ["Less", "More"] + (["Today"] if current else []),
                )
                samples = legend.findall("./{*}g/{*}use[@href='#spark']")
                self.assertEqual(len(samples), 4)
                self.assertIsNotNone(legend.find(".//{*}path[@id='spark']"))
                self.assertEqual(len(legend.findall(".//*[@class='pulse']")), int(current))
                sizes = [float(n.get("transform").split("scale(")[1][:-1]) for n in samples]
                opacity = [float(n.get("opacity")) for n in samples]
                self.assertEqual(sizes, [round(6.6 * stellar_size(n), 3) for n in (1, 3, 7, 15)])
                self.assertEqual(opacity, sorted(set(opacity)))
                self.assertNotIn(b"Larger stars =", image)
                self.assertNotIn("Start", labels)
                self.assertEqual(
                    "Today" in labels, self.data["through"] == self.data["as_of_date"]
                )
                self.assertEqual(len(month_groups(d for d, n in entries)), 12)

    def test_full_week_boundaries(self):
        for days in range(365,373):
            for compact in (False,True):
                orbit = layout(compact, days)
                self.assertEqual(len(set(orbit.xy)), days)
                self.assertEqual(orbit.xy[-1], layout(compact).xy[-1])

    def test_marker_and_scale(self):
        stale = dict(self.data)
        stale["as_of_date"] = str(
            date.fromisoformat(stale["through"]) + timedelta(days=1)
        )
        self.assertNotIn(b">Today<", timeline(json.dumps(stale).encode(), False, True))
        self.assertTrue(
            all(stellar_size(n) < stellar_size(n + 1) for n in range(1, 500))
        )
        with self.assertRaises(ValueError):
            timeline(
                json.dumps(dict(self.data, daily_counts=[])).encode(), False, False
            )


if __name__ == "__main__":
    unittest.main()
