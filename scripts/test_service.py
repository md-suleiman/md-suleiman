"""Offline tests for the Vercel function. Install requirements.txt first."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api import profile
from vercel.blob.errors import BlobNotFoundError


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.record = None
        self.now = 1800000001
        for key in ("expires", "revision", "images", "source", "timestamps"):
            self.addCleanup(setattr, profile, key, getattr(profile, key))
        profile.expires = 0

    def read(self):
        if self.record is None:
            raise BlobNotFoundError("no stored data")
        return self.record

    def write(self, path, body, **options):
        self.assertEqual(path, "profile.json")
        self.assertEqual(options["access"], "private")
        self.assertEqual(options["cache_control_max_age"], 900)
        self.record = json.loads(body)

    def test_switch_as_one_snapshot_and_serve_stale_on_error(self):
        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
        ):
            original = profile.seed
            updated = {**original, "commits": original["commits"] + 1}
            self.assertEqual(profile.publish(original, 1, self.now), "published")
            self.assertEqual(profile.publish(original, 2, self.now + 1), "unchanged")
            near_boundary = self.now + profile.SLOT_SECONDS - 2
            self.assertEqual(profile.publish(updated, 3, near_boundary), "published")
            boundary = self.record["switch_at"]
            self.assertGreaterEqual(boundary - near_boundary, profile.PROPAGATION_SECONDS)
            self.assertEqual(boundary % profile.SLOT_SECONDS, 0)
            self.assertEqual(profile.current(boundary - 1)[0], profile.compiled(original)[0])
            self.assertEqual(profile.current(boundary)[0], profile.compiled(updated)[0])
            with patch.object(profile, "stored", side_effect=TimeoutError):
                files, _, source, _ = profile.current(boundary + 301)
                self.assertEqual(source, "memory")
                self.assertEqual(files, profile.compiled(updated)[0])
            with self.assertRaises(ValueError):
                profile.publish(original, 1, self.now + 4)
            with self.assertRaises(ValueError):
                profile.publish({**updated, "daily_counts": []}, 4, self.now + 5)
            self.assertEqual(self.record["snapshot"], updated)

    def test_proxy_lifetime_and_conditional_request_across_revisions(self):
        def get(etag=None):
            request = Mock(path="/stats/streak.svg", command="GET")
            request.headers = {"If-None-Match": etag} if etag else {}
            profile.handler.do_GET(request)
            headers = dict(call.args for call in request.send_header.call_args_list)
            self.assertIn("max-age=0", headers["Cache-Control"])
            self.assertIn("s-maxage=60", headers["Cache-Control"])
            self.assertIn("no-cache", headers["Cache-Control"])
            self.assertIn("s-maxage=119,", headers["Vercel-CDN-Cache-Control"])
            return request, headers

        with patch.object(profile, "current") as current:
            current.return_value = ({"streak.svg": b"old"}, "a", "blob", 119)
            first, headers = get()
            first.send_response.assert_called_once_with(200)
            cached, _ = get("W/" + headers["ETag"])
            cached.send_response.assert_called_once_with(304)
            cached.wfile.write.assert_not_called()
            current.return_value = ({"streak.svg": b"new"}, "b", "blob", 119)
            updated, changed = get(headers["ETag"])
            updated.send_response.assert_called_once_with(200)
            updated.wfile.write.assert_called_once_with(b"new")
            self.assertNotEqual(headers["ETag"], changed["ETag"])

    def test_only_trusted_workflow_can_publish(self):
        valid = {
            "repository_id": "1491820047",
            "workflow_ref": profile.WORKFLOW,
            "ref": "refs/heads/main",
            "event_name": "schedule",
            "iat": 123,
        }
        with (
            patch.object(profile.KEYS, "get_signing_key_from_jwt"),
            patch.object(profile.jwt, "decode") as decode,
        ):
            decode.return_value = valid
            self.assertEqual(profile.authorize("test", b"sample"), 123)
            self.assertEqual(
                decode.call_args.kwargs["audience"], "midnight-profile:" + profile.digest(b"sample")
            )
            for change in (
                {"repository_id": "123"},
                {"ref": "refs/heads/other"},
                {"event_name": "pull_request"},
                {"workflow_ref": "other"},
            ):
                decode.return_value = {**valid, **change}
                with self.assertRaises(PermissionError):
                    profile.authorize("test", b"sample")

    def test_backup_checks_age_and_recovers_after_a_gap(self):
        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
            patch.object(profile, "collect") as collect,
        ):
            profile.publish(profile.seed, self.now, self.now)
            self.assertEqual(profile.standby(self.now + 900), "recent collection")
            collect.assert_not_called()
            collect.return_value = {**profile.seed, "commits": profile.seed["commits"] + 1}
            with patch.object(profile.time, "time", return_value=self.now + 7200):
                self.assertEqual(profile.standby(self.now + 7200), "published")
            self.assertEqual(self.record["snapshot"], collect.return_value)

    def test_separate_check_and_change_times(self):
        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
        ):
            profile.publish(profile.seed, 1, self.now)
            with patch.object(profile, "compiled") as render:
                self.assertEqual(profile.publish(profile.seed, 2, self.now + 1800), "unchanged")
                render.assert_not_called()
            self.assertEqual(self.record["saved_at"], self.now)
            self.assertEqual(self.record["collected_at"], self.now + 1800)
            with patch.object(profile, "collect") as collect:
                self.assertEqual(profile.standby(self.now + 2200), "recent collection")
                collect.assert_not_called()
            update = dict(profile.seed, commits=profile.seed["commits"] + 1)
            profile.publish(update, 3, self.now + 3600)
            self.assertEqual(self.record["contributions_changed_at"], self.now)
            self.assertEqual(self.record["saved_at"], self.now + 3600)
            with (
                patch.object(profile, "collect", side_effect=TimeoutError),
                self.assertRaises(TimeoutError),
            ):
                profile.standby(self.now + 7200)
            self.assertEqual(self.record["collected_at"], self.now + 3600)

    def test_cache_reuse_and_cold_fallback(self):
        profile.images = {}
        profile.source = "bundled"
        with patch.object(profile, "stored", side_effect=TimeoutError):
            files, revision, source, _ = profile.current(self.now)
            self.assertEqual(source, "bundled")
            self.assertEqual(set(files), profile.BASE_FILES)
            self.assertEqual(revision, profile.compiled(profile.seed)[1])
        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
        ):
            profile.publish(profile.seed, 1, self.now)
            with patch.object(profile, "render") as render:
                self.assertEqual(profile.current(self.now + 301)[0], files)
                self.assertEqual(profile.current(self.now + 601)[0], files)
                render.assert_not_called()

    def test_schedule_is_read_only_and_half_hourly(self):
        workflow = profile.ROOT / ".github/workflows/snapshot.yml"
        text = workflow.read_text()
        self.assertEqual(text.count("cron:"), 1)
        self.assertIn("cron: '17,47 * * * *'", text)
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("contents: read", text)
        self.assertNotIn("contents: write", text)
        self.assertNotIn("git push", text)

    def test_coalesced_overdue_reads_and_locked_backup(self):
        from concurrent.futures import ThreadPoolExecutor

        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
        ):
            profile.publish(profile.seed, 1, self.now)
        with (
            patch.object(profile, "stored", side_effect=self.read) as read,
            patch.object(profile, "collect") as collect,
        ):
            with ThreadPoolExecutor(8) as pool:
                results = list(pool.map(profile.current, [self.now + 3600] * 12))
            self.assertEqual(read.call_count, 1)
            self.assertLessEqual(results[0][3], 60)
            self.assertTrue(all(item == results[0] for item in results))
            with profile.BACKUP_LOCK:
                self.assertEqual(profile.standby(self.now + 3600), "collection in progress")
            collect.assert_not_called()

    def test_hobby_write_budget(self):
        with (
            patch.object(profile, "stored", self.read),
            patch.object(profile.blob, "put_blob", self.write),
        ):
            midnight = self.now - self.now % 86400
            for minute in range(0, 1440, 15):
                data = {**profile.seed, "commits": minute}
                profile.publish(data, midnight + minute * 60, midnight + minute * 60)
            self.assertLessEqual(self.record["writes"] * 31, 1800)
            self.assertEqual(self.record["writes"], profile.MAX_WRITES_PER_DAY)


if __name__ == "__main__":
    unittest.main()
