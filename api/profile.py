"""Render the MIDNIGHT profile from a single validated, persistent GitHub snapshot."""

import hashlib
import hmac
import json
import os
import sys
import threading
import time
from datetime import date, datetime, timedelta
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import jwt
from vercel.blob import sync as blob
from vercel.blob.errors import BlobNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from galaxy import VARIANTS, galaxy  # noqa: E402
from github_data import api, collect  # noqa: E402
from refresh import SNAPSHOT, render, validate  # noqa: E402
from timeline import VARIANTS as TIMELINES, timeline  # noqa: E402

ISSUER = "https://token.actions.githubusercontent.com"
KEYS = jwt.PyJWKClient(ISSUER + "/.well-known/jwks", timeout=6)
WORKFLOW = "md-suleiman/md-suleiman/.github/workflows/snapshot.yml@refs/heads/main"
STORE_KEY = "profile.json"
SLOT_SECONDS = 300
PROPAGATION_SECONDS = 60
FRESH_SECONDS = 2 * 3600
BASE_FILES = {"profile.json"} | {
    name + suffix + ".svg"
    for name in ("overview", "streak", "calendar-dark", "calendar-light")
    for suffix in ("", "-compact")
}
LOCK = threading.Lock()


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


def stored():
    return json.loads(blob.get_blob(STORE_KEY, access="private").body)


def current(now):
    global images, revision, source, expires
    with LOCK:
        if now >= expires:
            try:
                record = stored()
                data = record["snapshot"]
                if now < record["switch_at"]:
                    data = record["previous"]
                images, revision = compiled(data)
                source = "blob"
                expires = (now // SLOT_SECONDS + 1) * SLOT_SECONDS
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
        if old and old["snapshot"] == data:
            return "unchanged"
        if old and (issued_at <= old["issued_at"] or data["through"] < old["snapshot"]["through"]):
            raise ValueError("Stale snapshot")
        writes = 0
        if old and now // 86400 == old["saved_at"] // 86400:
            writes = old["writes"]
            # Keep headroom under 2,000 advanced operations/month even under heavy activity.
            if writes >= 24 and now - old["saved_at"] < 45 * 60:
                return "deferred by write budget"
        # Unchanged submissions and budget deferrals need no SVG work.
        compiled(data)
        previous = data
        if old:
            previous = old["snapshot"] if now >= old["switch_at"] else old["previous"]
        # Allow Blob to invalidate the old object in every region before the
        # first shared cache boundary at which any image can show new data.
        switch_at = ((now + PROPAGATION_SECONDS) // SLOT_SECONDS + 1) * SLOT_SECONDS
        record = {
            "snapshot": data,
            "previous": previous,
            "switch_at": switch_at if old else now,
            "saved_at": now,
            "issued_at": issued_at,
            "writes": writes + 1,
        }
        blob.put_blob(
            STORE_KEY,
            json.dumps(record, separators=(",", ":")).encode(),
            access="private",
            content_type="application/json",
            allow_overwrite=bool(old),
            cache_control_max_age=900,
        )
        expires = 0
        return "published"


def recent_collection(now):
    # A successful job can report unchanged data without touching Blob.
    # Use its start time so a delayed run cannot extend the freshness window.
    path = "/repos/md-suleiman/md-suleiman/actions/workflows/snapshot.yml/runs"
    try:
        runs = api(path + "?branch=main&status=success&per_page=1&exclude_pull_requests=true")
        for run in runs["workflow_runs"]:
            if run["event"] in {"schedule", "workflow_dispatch"}:
                started = datetime.fromisoformat(run["run_started_at"]).timestamp()
                return 0 <= now - started < FRESH_SECONDS
    except HTTPError as exc:
        if exc.code not in (404, 410):
            raise
    except (KeyError, TypeError, ValueError):
        # An unexpected response format is no evidence of freshness.
        pass
    return False


def standby(now):
    # GitHub can suspend cron runs on inactive public repositories. The independent
    # Vercel schedule uses the collector's public REST/HTML path only after a gap.
    try:
        previous = stored()
    except BlobNotFoundError:
        previous = None
    if previous and now - previous["saved_at"] < FRESH_SECONDS:
        return "recent snapshot"
    if previous and recent_collection(now):
        return "recent collection"
    return publish(collect(), now, int(time.time()))


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        filename = parse_qs(url.query).get("file", [Path(url.path).name])[0]
        if filename not in BASE_FILES and filename not in VARIANTS and filename not in TIMELINES:
            self.send_error(404)
            return
        files, version, origin, ttl = current(int(time.time()))
        # Render only the requested artwork from the cards' exact snapshot.
        if filename in TIMELINES:
            body = timeline(files["profile.json"], *TIMELINES[filename])
        elif filename in VARIANTS:
            body = galaxy(files["profile.json"], *VARIANTS[filename])
        else:
            body = files[filename]
        content_type = "application/json" if filename == "profile.json" else "image/svg+xml"
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Midnight-Snapshot", version)
        self.send_header("X-Midnight-Source", origin)
        self.send_header("ETag", '"' + digest(body) + '"')
        self.send_header("Cache-Control", f"public, max-age={min(60, ttl)}, must-revalidate")
        self.send_header("Vercel-CDN-Cache-Control", f"public, s-maxage={ttl}, stale-if-error=86400")
        self.end_headers()
        if self.command != "HEAD":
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
