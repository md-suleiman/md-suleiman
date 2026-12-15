"""Adapter for the same Python renderers used by local previews and the prior host."""
import json
from datetime import datetime
from xml.etree import ElementTree as ET

from github_data import parse_public_window
from refresh import render, validate, SNAPSHOT
from timeline import VARIANTS, timeline


def calendar_window(page, when):
    start, end, days = parse_public_window(page, datetime.fromisoformat(when))
    return json.dumps({"from": str(start), "through": str(end), "daily_counts": days})


def make_files(data):
    validate(data)
    result = render(data)
    raw = result.pop(SNAPSHOT)
    files = {"/profile.json": raw}
    files.update({"/" + name.removeprefix("assets/"): value for name, value in result.items()})
    for name, flags in VARIANTS.items():
        text = timeline(raw.encode(), *flags).decode()
        xml = ET.fromstring(text)
        if json.loads(xml.find("{*}metadata").text)["daily_counts"] != data["daily_counts"]:
            raise ValueError("Timeline differs from the calendar")
        files["/galaxy/" + name.removeprefix("galaxy-")] = text
    return json.dumps(files, separators=(",", ":"), ensure_ascii=False)


def encode(raw):
    return make_files(json.loads(raw))
