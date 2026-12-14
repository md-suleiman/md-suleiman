"""Refresh locally stored data art. Render and validate the whole set before installing it."""

import argparse
import json
import tempfile
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from datetime import date
from pathlib import Path

from arcade import arcade
from cards import stats_pair, streak_card
from github_data import USER, collect
from svg import ROOT

SNAPSHOT = "data/profile.json"


def validate(data):
    start, end = (date.fromisoformat(data[k]) for k in ("from", "through"))
    length = (end - start).days + 1
    if data["user"] != USER or not 365 <= length <= 372 or len(data["daily_counts"]) != length:
        raise ValueError("Expected a complete public contribution year for the profile owner")
    numbers = [data[k] for k in ("stars", "repositories", "commits", "pull_requests", "issues")]
    if any(
        type(n) is not int or n < 0
        for n in [*numbers, *data["daily_counts"], *data["language_bytes"].values()]
    ):
        raise ValueError("Malformed GitHub counts")


def render(data):
    validate(data)
    files = {SNAPSHOT: json.dumps(data, ensure_ascii=False, indent=2) + "\n"}
    for compact in (False, True):
        suffix = "-compact" if compact else ""
        files[f"assets/stats/overview{suffix}.svg"] = stats_pair(data, compact)
        files[f"assets/stats/streak{suffix}.svg"] = streak_card(data, compact)
        for light in (False, True):
            theme = "light" if light else "dark"
            files[f"assets/pacman/calendar-{theme}{suffix}.svg"] = arcade(data, light, compact)
    for path, content in files.items():
        if path.endswith(".svg"):
            ET.fromstring(content)
    return files


def install(files, root=ROOT):
    staged = {}
    previous = {}
    with ExitStack() as cleanup:
        for name, content in files.items():
            dest = root / name
            encoded = content.encode()
            old = dest.read_bytes() if dest.exists() else None
            if old == encoded:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Siblings inherit the destination folder's normal Windows permissions.
            with tempfile.NamedTemporaryFile(
                dir=dest.parent, prefix=".midnight-", delete=False
            ) as tmp:
                stage = Path(tmp.name)
                cleanup.callback(stage.unlink, missing_ok=True)
                tmp.write(encoded)
            stage.chmod(0o644)
            staged[dest] = stage
            previous[dest] = old
        installed = []
        try:
            for dest, stage in staged.items():
                stage.replace(dest)
                installed.append(dest)
        except OSError:
            for dest in reversed(installed):
                if previous[dest] is None:
                    dest.unlink()
                else:
                    dest.write_bytes(previous[dest])
            raise
    print(f"{len(staged)} files updated.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Render the checked-in snapshot without network access.",
    )
    args = parser.parse_args()
    try:
        snapshot = (
            json.loads((ROOT / SNAPSHOT).read_text(encoding="utf8")) if args.offline else collect()
        )
        install(render(snapshot))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        raise SystemExit(f"Refresh failed: {error}") from None
