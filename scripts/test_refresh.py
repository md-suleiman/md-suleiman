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

from arcade import chase
from cards import streaks
from github_data import (
    PublicCalendar,
    calendar,
    collect,
    repository_languages,
    request,
    search_count,
)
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

    def snapshot_at(self, instant, counts):
        days = [{"date": str(d), "contributionCount": n} for d, n in counts.items()]
        response = {
            "data": {
                "user": {
                    "contributionsCollection": {
                        "contributionCalendar": {"weeks": [{"contributionDays": days}]}
                    }
                }
            }
        }
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": "offline-test"}),
            patch("github_data.request", return_value=json.dumps(response).encode()) as get,
            patch("github_data.api", return_value=[]),
            patch("github_data.search_count", return_value=0),
        ):
            snapshot = collect(datetime.fromisoformat(instant))
        return snapshot, get.call_args_list[0].kwargs["query"]["variables"]["to"]

    def test_utc_rollover_closes_yesterdays_grace(self):
        jan1 = date(2027, 1, 1)
        counts = {jan1 - timedelta(days=i): 0 for i in range(366)}
        counts[date(2026, 12, 30)] = 3
        for instant, through, cutoff, current in [
            ("2027-01-01T05:29:59+05:30", "2026-12-31", "2026-12-31T23:59:59Z", 1),
            ("2026-12-31T16:00:00-08:00", "2027-01-01", "2027-01-01T00:00:00Z", 0),
        ]:
            snapshot, query_end = self.snapshot_at(instant, counts)
            self.assertEqual((snapshot["through"], query_end), (through, cutoff))
            files = render(snapshot)
            self.assertIn(f"Current streak {current} days", files["assets/stats/streak.svg"])
            self.assertIn(f"{through}: 0 contributions", files["assets/pacman/calendar-dark.svg"])

    def test_unreported_today_and_missing_interior_day(self):
        today = date(2028, 3, 1)
        counts = {today - timedelta(days=i): 0 for i in range(1, 366)}
        counts[date(2028, 2, 29)] = 2
        snapshot, _ = self.snapshot_at("2028-03-01T00:02:00+00:00", counts)
        self.assertEqual(snapshot["through"], "2028-02-29")
        self.assertEqual(snapshot["as_of_date"], "2028-03-01")
        self.assertEqual(snapshot["daily_counts"], [0] * 364 + [2])
        files = render(snapshot)
        self.assertIn("Current streak 1 days", files["assets/stats/streak.svg"])
        self.assertNotIn("2028-03-01:", files["assets/pacman/calendar-dark.svg"])
        del counts[date(2028, 2, 28)]
        with self.assertRaises(KeyError):
            self.snapshot_at("2028-03-01T00:02:00+00:00", counts)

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
