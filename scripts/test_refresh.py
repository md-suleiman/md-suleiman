"""Regression checks for the calendar contract and last-good refresh behavior."""

import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree as ET

from arcade import PITCH, chase, month_labels
from cards import stats_pair, streaks
from github_data import (
    PublicCalendar,
    public_window,
    collect,
    repository_languages,
    request,
    search_count,
)
from refresh import ROOT, SNAPSHOT, install, render


class CalendarLabels(unittest.TestCase):
    def test_short_opening_month(self):
        start = date(2025, 12, 14)
        labels = month_labels(start, date(2026, 12, 15), start)
        self.assertEqual([m for _, m in labels], "Dec Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())
        dec, jan, feb = (x for x, _ in labels[:3])
        self.assertGreater(jan - dec, 2 * PITCH)
        self.assertLess(jan, 24 + 3 * PITCH)
        self.assertEqual(feb, 24 + 7 * PITCH + 9)

    def test_rolling_months(self):
        # Exercise every opening weekday, leap day and both sides of the mobile fold.
        day = timedelta(days=1)
        for offset in range(366):
            first = date(2024, 1, 1) + day * offset
            sunday = first - day * ((first.weekday() + 1) % 7)
            for count in range(365, 373):
                last = first + day * (count - 1)
                weeks = (last - sunday).days // 7 + 1
                mid = (weeks + 1) // 2
                for a, b in [(0, weeks), (0, mid), (mid, weeks)]:
                    origin = sunday + a * 7 * day
                    lo, hi = max(origin, first), min(sunday + (7 * b - 1) * day, last)
                    labels = month_labels(lo, hi, origin)
                    span = (hi.year - lo.year) * 12 + hi.month - lo.month + 1
                    expected = [date(2000, (lo.month - 1 + i) % 12 + 1, 1).strftime("%b")
                                for i in range(span)]
                    self.assertEqual([m for _, m in labels], expected, (lo, hi))
                    centers = [x for x, _ in labels]
                    self.assertGreaterEqual(centers[0], 10)
                    self.assertLessEqual(centers[-1] + 10, (b - a) * PITCH + 48)
                    self.assertTrue(all(y - x >= 26 for x, y in zip(centers, centers[1:])))


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / SNAPSHOT).read_text())

    def test_public_commit_period_is_accessible(self):
        for compact in (True, False):
            card = ET.fromstring(stats_pair(self.data, compact))
            text = [el.text for el in card.findall(".//{*}text")]
            row = text.index("Public commits")
            self.assertEqual(text[row + 1], f"{self.data['commits']:,}")
            self.assertNotIn("Total commits", text)
            self.assertNotIn(" days", " ".join(text))
            description = card.find("{*}desc").text
            self.assertIn(f"from {self.data['from']} through {self.data['through']}", description)

    def test_streak_boundaries(self):
        self.assertEqual(streaks([4, 2, 0, 1]), (7, 1, 2))
        self.assertEqual(streaks([2, 1, 7, 0]), (10, 0, 3))
        self.assertEqual(streaks([0] * 365), (0, 0, 0))
        self.assertEqual(streaks([1] * 365), (365, 365, 365))

    def test_open_date_only_gets_one_day_of_grace(self):
        cases = [
            ([2, 3, 0], (5, 2, 2)),  # Nothing reported today.
            ([2, 3, 4], (9, 3, 3)),  # Today extends yesterday's run once.
            ([2, 3, 0, 0], (5, 0, 2)),  # Yesterday was missed.
            ([2, 3, 0, 4], (9, 1, 2)),  # A new run starts today.
            ([0, 0], (0, 0, 0)),
        ]
        for days, expected in cases:
            with self.subTest(days=days):
                self.assertEqual(streaks(days, last_day_is_open=True), expected)

    def page(self, counts, total=None):
        if total is None:
            total = sum(counts.values())
        return (
            f"<h2>{total} contributions in the last year</h2>"
            + "".join(
                f'<td id="d{i}" data-date="{day}"></td><tool-tip for="d{i}">{n or "No"} contributions on {day}.</tool-tip>'
                for i, (day, n) in enumerate(counts.items())
            )
        ).encode()

    def test_native_window_utc_and_anonymous_calendar(self):
        first = date(2025, 12, 14)
        for length in range(365, 373):
            counts = {first + timedelta(days=i): 0 for i in range(length)}
            last = max(counts)
            counts[first] = 4
            counts[last] = 3
            with (
                patch.dict(os.environ, {"GITHUB_TOKEN": "offline-test"}),
                patch("github_data.request", return_value=self.page(counts)) as req,
                patch("github_data.api", return_value=[]),
                patch("github_data.search_count", return_value=225),
            ):
                snap = collect(datetime.fromisoformat(f"{last}T05:30:00+05:30"))
            req.assert_called_once_with("https://github.com/users/md-suleiman/contributions")
            self.assertEqual((snap["from"], snap["through"]), (str(first), str(last)))
            self.assertEqual(snap["daily_counts"], list(counts.values()))
            self.assertEqual(snap["commits"], 225)
            self.assertIn("7 contributions", render(snap)["assets/stats/streak.svg"])

    def test_missing_or_inconsistent_dates(self):
        start = date(2027, 2, 28)
        counts = {start + timedelta(days=i): 0 for i in range(368)}
        counts[date(2028, 2, 29)] = 3
        now = datetime.fromisoformat("2028-03-02T00:00:02+00:00")
        with patch("github_data.request", return_value=self.page(counts)):
            self.assertEqual(public_window(now)[1], date(2028, 3, 1))
        with (
            patch("github_data.request", return_value=self.page(counts, 5)),
            self.assertRaises(ValueError),
        ):
            public_window(now)
        del counts[date(2028, 2, 29)]
        with (
            patch("github_data.request", return_value=self.page(counts)),
            self.assertRaises(ValueError),
        ):
            public_window(now)

    def test_chase_is_closed_and_visits_each_active_cell(self):
        for points in ([], [(2, 3)], [(0, 5), (21, 0), (21, 1), (52, 6)]):
            route = chase(points, [(0, 0), (52, 6)])
            self.assertEqual(route[0], route[-1])
            self.assertTrue(set(points) <= set(route))
            self.assertTrue(
                all(abs(x - a) + abs(y - b) == 1 for (x, y), (a, b) in zip(route, route[1:]))
            )

    def test_tooltip_contract(self):
        parser = PublicCalendar()
        parser.feed(
            '<td id="q" data-date="2026-01-01"></td><tool-tip for="q">1 contribution on January 1st.</tool-tip>'
        )
        self.assertEqual(list(parser.counts().values()), [1])
        parser.tips["q"] = "Unavailable"
        with self.assertRaises(ValueError):
            parser.counts()

    def test_incomplete_search_rejected(self):
        with (
            patch("github_data.api", return_value={"incomplete_results": True, "total_count": 0}),
            self.assertRaises(RuntimeError),
        ):
            search_count("issues", "is:pr")

    def test_language_batch_exclusions_and_full_breakdown(self):
        repos = [
            {"name": name, "fork": fork, "node_id": name, "full_name": f"md-suleiman/{name}"}
            for name, fork in [
                ("one", False),
                ("two", False),
                ("fork", True),
                ("md-suleiman", False),
            ]
        ]
        nodes = [
            {
                "id": name,
                "languages": {
                    "edges": [{"size": 30, "node": {"name": "C"}}],
                    "pageInfo": {"hasNextPage": name == "two"},
                },
            }
            for name in ("one", "two")
        ]
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": "offline-test"}),
            patch("github_data.graphql", return_value={"nodes": nodes}) as batch,
            patch("github_data.api", return_value={"C": 25, "Python": 50}) as rest,
        ):
            self.assertEqual(repository_languages(repos), {"C": 55, "Python": 50})
            self.assertEqual(batch.call_args.args[1], {"ids": ["one", "two"]})
            rest.assert_called_once_with("/repos/md-suleiman/two/languages")
            nodes.pop()
            with self.assertRaises(RuntimeError):
                repository_languages(repos)

    def test_rate_limit_stops_long_wait(self):
        headers = Message()
        headers["Retry-After"] = "120"
        error = HTTPError("https://api.github.com", 429, "Too many requests", headers, None)
        with (
            patch("github_data.urlopen", side_effect=error),
            patch("github_data.time.sleep") as sleep,
            self.assertRaises(RuntimeError),
        ):
            request("https://api.github.com/rate_limit")
        sleep.assert_not_called()

    def test_noop_and_failed_refresh_preserve_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files = render(self.data)
            install(files, root)

            def state():
                return {
                    name: ((root / name).stat().st_mtime_ns, (root / name).read_bytes())
                    for name in files
                }

            before = state()
            install(render(self.data), root)
            self.assertEqual(before, state())
            with self.assertRaises(ValueError):
                install(render({**self.data, "daily_counts": self.data["daily_counts"][:-1]}), root)
            self.assertEqual(before, state())

    def test_partial_install_rolls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            install({"a": "old-a", "b": "old-b"}, root)
            replace = Path.replace

            def limited_replace(stage, destination):
                if destination.name == "b":
                    raise PermissionError("simulated locked destination")
                return replace(stage, destination)

            with patch.object(Path, "replace", limited_replace), self.assertRaises(PermissionError):
                install({"a": "new-a", "b": "new-b"}, root)
            self.assertEqual(
                {p.name: p.read_text() for p in root.iterdir()}, {"a": "old-a", "b": "old-b"}
            )


if __name__ == "__main__":
    unittest.main()
