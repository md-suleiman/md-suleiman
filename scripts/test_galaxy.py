"""Offline checks for the optional profile visualization."""

import json
import math
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

from galaxy import VARIANTS, galaxy, orbits, scale
from galaxy_preview import build
from svg import ROOT


def positions(root):
    return {
        g.get("data-date"): g.get("transform") for g in root.findall(".//*[@data-date]")
    }


class GalaxyTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "data/profile.json").read_bytes()
        self.data = json.loads(self.raw)
        self.start = date.fromisoformat(self.data["from"])

    def test_every_date_maps_once_in_all_variants(self):
        expected = {
            str(self.start + timedelta(days=i)): n
            for i, n in enumerate(self.data["daily_counts"])
        }
        for light, compact in VARIANTS.values():
            raw = galaxy(self.raw, light, compact)
            root = ET.fromstring(raw)
            groups = root.findall(".//*[@data-date]")
            self.assertEqual(len(groups), 365)
            self.assertEqual(len(set(positions(root).values())), 365)
            self.assertEqual(
                {g.get("data-date"): int(g.get("data-count")) for g in groups}, expected
            )
            for node in groups:
                icon = node.find("{*}use").get("href")
                self.assertEqual(
                    icon, "#lit" if int(node.get("data-count")) else "#quiet"
                )
            self.assertNotIn(b"<script", raw)
            self.assertIn(b"prefers-reduced-motion", raw)
            self.assertLess(len(raw), 380000)
            for item in root.iter():
                self.assertTrue(
                    item.get("href", "#").startswith(("#", "data:image/webp;base64,"))
                )

    def test_rollover_keeps_surviving_dates_fixed(self):
        old = positions(ET.fromstring(galaxy(self.raw, False, False)))
        updated = {
            **self.data,
            "from": str(self.start + timedelta(days=1)),
            "through": str(self.start + timedelta(days=365)),
            "as_of_date": str(self.start + timedelta(days=365)),
            "daily_counts": self.data["daily_counts"][1:] + [0],
        }
        root = ET.fromstring(galaxy(json.dumps(updated).encode(), False, False))
        new = positions(root)
        shared = old.keys() & new.keys()
        self.assertEqual(len(shared), 364)
        for day in shared:
            self.assertEqual(old[day], new[day])
        self.assertEqual(
            root.find(".//*[@id='open-day']").get("transform"), new[updated["through"]]
        )
        updated["as_of_date"] = str(self.start + timedelta(days=366))
        root = ET.fromstring(galaxy(json.dumps(updated).encode(), False, False))
        self.assertIsNone(root.find(".//*[@id='open-day']"))
        self.assertTrue(all(scale(n) < scale(n + 1) for n in range(1, 500)))

    def test_markers_stay_inside_both_frames(self):
        for rx, aspect, tilt, w, h in [
            (438, 0.455, -13, 960, 464),
            (228, 0.68, -19, 500, 362),
        ]:
            t = math.radians(tilt)
            for x, y in orbits():
                for phase in range(-4, 5):
                    angle = math.radians(phase)
                    u = rx * (x * math.cos(angle) - y * math.sin(angle))
                    v = rx * aspect * (x * math.sin(angle) + y * math.cos(angle))
                    self.assertLess(abs(u * math.cos(t) - v * math.sin(t)), w / 2 - 13)
                    self.assertLess(abs(u * math.sin(t) + v * math.cos(t)), h / 2 - 13)

    def test_comparison_is_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            html = (Path(tmp) / "index.html").read_text(encoding="utf-8")
            self.assertIn("/galaxy/dark-compact.svg", html)
            self.assertIn("/pacman/calendar-dark-compact.svg", html)
            self.assertNotIn(
                "/galaxy/", (ROOT / "README.md").read_text(encoding="utf-8")
            )
            self.assertEqual(
                (Path(tmp) / "assets/hero/terminal.svg").read_bytes(),
                (ROOT / "assets/hero/terminal.svg").read_bytes(),
            )


if __name__ == "__main__":
    unittest.main()
