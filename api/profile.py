"""Render the MIDNIGHT profile from a single validated, persistent GitHub snapshot."""

import hashlib
import hmac
import json
import os
import sys
import threading
import time
from datetime import date, timedelta
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import jwt
from vercel.blob import sync as blob
from vercel.blob.errors import BlobNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from galaxy import VARIANTS, galaxy  # noqa: E402
from github_data import collect  # noqa: E402
from refresh import SNAPSHOT, render, validate  # noqa: E402
from timeline import VARIANTS as TIMELINES, timeline  # noqa: E402

ISSUER = "https://token.actions.githubusercontent.com"
KEYS = jwt.PyJWKClient(ISSUER + "/.well-known/jwks", timeout=6)
WORKFLOW = "md-suleiman/md-suleiman/.github/workflows/snapshot.yml@refs/heads/main"
STORE_KEY = "profile.json"
SLOT_SECONDS = 120
PROPAGATION_SECONDS = 60
FRESH_SECONDS = 28 * 60
MAX_WRITES_PER_DAY = 50
BASE_FILES = {"profile.json"} | {
    name + suffix + ".svg"
    for name in ("overview", "streak", "calendar-dark", "calendar-light")
    for suffix in ("", "-compact")
}
LOCK = threading.RLock()


def digest(body):
    return hashlib.sha256(body).hexdigest()


def authorize(token, body):
    key = KEYS.get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        key.key,
        algorithms=["RS256"],
        audience="midnight-profile:" + digest(body),
        issuer=ISSUER,
        options={"require": ["exp", "iat", "nbf", "sub", "run_id"]},
    )
    if (
        claims.get("repository_id") != "1491820047"
        or claims.get("ref") != "refs/heads/main"
        or claims.get("workflow_ref") != WORKFLOW
        or claims.get("event_name") not in {"schedule", "workflow_dispatch"}
    ):
        raise PermissionError("Unexpected workflow identity")
    return claims["iat"]


def compiled(snapshot):
    return _compile(json.dumps(snapshot, separators=(",", ":")))


@lru_cache(maxsize=2)
def _compile(encoded):
    files = render(json.loads(encoded))
    content = {Path(path).name: text.encode() for path, text in files.items()}
    return content, digest(content["profile.json"])[:20]


# This checked-in snapshot is also available during a cold start with a storage outage.
seed = json.loads((ROOT / SNAPSHOT).read_bytes())
images, revision = {}, ""
source = "bundled"
expires = 0


# Metadata lives outside profile.json, so unchanged checks don't alter the
# image ETags or snapshot digest. The legacy record used saved_at alone.
timestamps = (0, 0, 0)


def stored():
    return json.loads(blob.get_blob(STORE_KEY, access="private").body)


def current(now):
    global images, revision, source, expires, timestamps
    with LOCK:
        if now >= expires:
            try:
                record = stored()
                data = record["snapshot"]
                stamp = record.get("collected_at", record["saved_at"])
                changed = record.get("contributions_changed_at", record["saved_at"])
                times = (stamp, record["saved_at"], changed)
                if now < record["switch_at"]:
                    data = record["previous"]
                    times = tuple(record.get("previous_times", (0, 0, 0)))
                images, revision = compiled(data)
                timestamps = times
                source = "blob"
                # Single-flight revalidation of private storage only. Anonymous
                # image requests must never fan out to GitHub or cause writes.
                slot = 60 if now - stamp >= FRESH_SECONDS else SLOT_SECONDS
                expires = (now // slot + 1) * slot
            except Exception as error:
                # Keep serving the last complete render on storage or validation errors.
                print("Snapshot unavailable:", type(error).__name__, flush=True)
                if not images:
                    images, revision = compiled(seed)
                if source == "blob":
                    source = "memory"
                expires = now + 30
        return images, revision, source, max(1, expires - now)


def publish(data, issued_at, now):
    global expires
    validate(data)
    as_of = date.fromisoformat(data["as_of_date"])
    if as_of - date.fromisoformat(data["through"]) not in (timedelta(), timedelta(days=1)):
        raise ValueError("Invalid date range")
    with LOCK:
        try:
            old = stored()
        except BlobNotFoundError:
            old = None
        same = old and old["snapshot"] == data
        if old and (issued_at <= old["issued_at"] or data["through"] < old["snapshot"]["through"]):
            if same:
                return "unchanged"
            raise ValueError("Stale snapshot")
        last_check = old.get("collected_at", old["saved_at"]) if old else 0
        writes = old["writes"] if old and now // 86400 == last_check // 86400 else 0
        if writes >= MAX_WRITES_PER_DAY:
            return "deferred by write budget"
        if same:
            # Preserve the prior switch and revision on a successful no-op.
            record = dict(old)
        else:
            compiled(data)
            previous, prior_times = data, (now, now, now)
            changed = now
            if old:
                prev_changed = old.get("contributions_changed_at", old["saved_at"])
                if all(data[k] == old["snapshot"][k] for k in ("from", "through", "daily_counts")):
                    changed = prev_changed
                if now >= old["switch_at"]:
                    previous = old["snapshot"]
                    prior_times = (last_check, old["saved_at"], prev_changed)
                else:
                    previous = old["previous"]
                    prior_times = old.get("previous_times", (0, 0, 0))
            switch_at = ((now + PROPAGATION_SECONDS) // SLOT_SECONDS + 1) * SLOT_SECONDS
            record = {
                "snapshot": data,
                "previous": previous,
                "previous_times": prior_times,
                "switch_at": switch_at if old else now,
                "saved_at": now,
                "contributions_changed_at": changed,
            }
        record.update(collected_at=now, issued_at=issued_at, writes=writes + 1)
        blob.put_blob(
            STORE_KEY,
            json.dumps(record, separators=(",", ":")).encode(),
            access="private",
            content_type="application/json",
            allow_overwrite=bool(old),
            cache_control_max_age=900,
        )
        expires = 0
        return "unchanged" if same else "published"


BACKUP_LOCK = threading.Lock()


def standby(now):
    # One authenticated hourly call, independent of Actions or visitor traffic.
    if not BACKUP_LOCK.acquire(blocking=False):
        return "collection in progress"
    try:
        try:
            previous = stored()
        except BlobNotFoundError:
            previous = None
        if previous:
            last = previous.get("collected_at", previous["saved_at"])
            if now - last < FRESH_SECONDS:
                return "recent collection"
        return publish(collect(), now, int(time.time()))
    finally:
        BACKUP_LOCK.release()


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        filename = parse_qs(url.query).get("file", [Path(url.path).name])[0]
        if filename not in BASE_FILES and filename not in VARIANTS and filename not in TIMELINES:
            self.send_error(404)
            return
        with LOCK:
            files, version, origin, ttl = current(int(time.time()))
            collected, changed, contributions = timestamps
        # Render only the requested artwork from the cards' exact snapshot.
        if filename in TIMELINES:
            body = timeline(files["profile.json"], *TIMELINES[filename])
        elif filename in VARIANTS:
            body = galaxy(files["profile.json"], *VARIANTS[filename])
        else:
            body = files[filename]
        content_type = "application/json" if filename == "profile.json" else "image/svg+xml"
        etag = '"' + digest(body) + '"'
        unchanged = self.headers.get("If-None-Match", "").removeprefix("W/") == etag
        self.send_response(304 if unchanged else 200)
        if not unchanged:
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Midnight-Snapshot", version)
        self.send_header("X-Midnight-Source", origin)
        for label, stamp in (
            ("Collected", collected),
            ("Changed", changed),
            ("Calendar-Changed", contributions),
        ):
            if stamp:
                self.send_header("X-Midnight-" + label, str(stamp))
        self.send_header("ETag", etag)
        # A downstream shared image cache may ignore no-cache on its own.
        # Keep browser validation, explicitly bound proxy freshness, and let
        # Vercel use the independent aligned slot below.
        self.send_header(
            "Cache-Control", "public, no-cache, max-age=0, s-maxage=60, must-revalidate"
        )
        self.send_header(
            "Vercel-CDN-Cache-Control", f"public, s-maxage={ttl}, stale-if-error=86400"
        )
        self.end_headers()
        if not unchanged and self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def do_POST(self):
        if urlsplit(self.path).path != "/api/profile":
            self.send_error(404)
            return
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            self.send_error(401)
            return
        try:
            secret = os.environ.get("CRON_SECRET")
            if secret and hmac.compare_digest(auth[7:], secret):
                result = standby(int(time.time()))
            else:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    self.send_error(413)
                    return
                body = self.rfile.read(length)
                issued_at = authorize(auth[7:], body)
                result = publish(json.loads(body), issued_at, int(time.time()))
        except (PermissionError, jwt.PyJWTError):
            self.send_error(403)
            return
        except (KeyError, ValueError, TypeError):
            self.send_error(400)
            return
        except Exception as error:
            print("Snapshot update failed:", type(error).__name__, flush=True)
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(result.encode())
