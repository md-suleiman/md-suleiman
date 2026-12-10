"""Regression checks for the calendar contract and last-good refresh behavior."""

import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from arcade import chase
from cards import streaks
from github_data import PublicCalendar, calendar, request, search_count
from refresh import ROOT, SNAPSHOT, install, render


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / SNAPSHOT).read_text())

    def test_streak_boundaries(self):
        self.assertEqual(streaks([4, 2, 0, 1]), (7, 1, 2))
        self.assertEqual(streaks([2, 1, 7, 0]), (10, 0, 3))
        self.assertEqual(streaks([0] * 365), (0, 0, 0))
        self.assertEqual(streaks([1] * 365), (365, 365, 365))

    def test_chase_is_closed_and_visits_each_active_cell(self):
        for points in ([], [(2, 3)], [(0, 5), (21, 0), (21, 1), (52, 6)]):
            route = chase(points, [(0, 0), (52, 6)])
            self.assertEqual(route[0], route[-1])
            self.assertTrue(set(points) <= set(route))
            self.assertTrue(
                all(abs(x - a) + abs(y - b) == 1 for (x, y), (a, b) in zip(route, route[1:]))
            )

    def test_graphql_exact_dates_and_missing_day(self):
        start = date.fromisoformat(self.data["from"])
        end = date.fromisoformat(self.data["through"])
        days = [
            {"date": str(start + timedelta(days=i)), "contributionCount": n}
            for i, n in enumerate(self.data["daily_counts"])
        ]
        calendar_data = {
            "weeks": [{"contributionDays": days[i : i + 7]} for i in range(0, len(days), 7)]
        }
        result = {
            "data": {"user": {"contributionsCollection": {"contributionCalendar": calendar_data}}}
        }
        with patch.dict(os.environ, {"GITHUB_TOKEN": "offline-test"}):
            with patch("github_data.request", return_value=json.dumps(result).encode()) as get:
                self.assertEqual(calendar(start, end), self.data["daily_counts"])
                variables = get.call_args.kwargs["query"]["variables"]
                self.assertEqual(variables["from"], str(start) + "T00:00:00Z")
                self.assertEqual(variables["to"], str(end) + "T23:59:59Z")
            calendar_data["weeks"][0]["contributionDays"].pop()
            with (
                patch("github_data.request", return_value=json.dumps(result).encode()),
                self.assertRaises(KeyError),
            ):
                calendar(start, end)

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
