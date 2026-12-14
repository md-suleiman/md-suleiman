"""Offline integrity checks used by the refresh workflow and local maintainers."""

import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from preview import preview
from refresh import render
from snapshot import SERVICE
from svg import ROOT
from timeline import VARIANTS, timeline


class Readme(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.images = []
        self.sources = []
        self.details = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        assert tag not in {"script", "style", "iframe"}, tag
        assert "style" not in a
        if tag == "a":
            self.links.append(a["href"])
        if tag == "details":
            self.details += 1
        if tag in {"source", "img"}:
            key = "srcset" if tag == "source" else "src"
            if a[key].startswith(SERVICE + "/galaxy/"):
                assert "galaxy-" + a[key].split("/")[-1] in VARIANTS
            else:
                local = a[key].replace(SERVICE + "/", "assets/")
                assert (ROOT / local).is_file(), a[key]
            self.sources.append(a[key])
        if tag == "img":
            assert a["alt"].strip()
            self.images.append(a["src"])


def check():
    readme = Readme()
    readme.feed((ROOT / "README.md").read_text(encoding="utf8"))
    assert readme.links == [
        "https://mdsuleiman.vercel.app/",
        "https://linkedin.com/in/mdsuleiman",
        "https://instagram.com/mdsuleiman_",
        "mailto:mdsuleiman.msm@gmail.com",
        SERVICE + "/arcade/",
    ]
    assert readme.details == 1 and readme.images[-1] == "assets/footer/signature-light.svg"
    data = json.loads((ROOT / "data/profile.json").read_text())
    for name, contents in render(data).items():
        assert (ROOT / name).read_bytes() == contents.encode(), "Stale generated file: " + name
    offline = preview()
    assert offline.count(SERVICE) == 1 and SERVICE + "/arcade/" in offline
    assert "/pacman/" not in offline
    for name, args in VARIANTS.items():
        assert "preview/galaxy/" + name.removeprefix("galaxy-") in offline
        ET.fromstring(timeline((ROOT / "data/profile.json").read_bytes(), *args))
    assets = list((ROOT / "assets").rglob("*.svg"))
    for file in assets:
        xml = ET.fromstring(file.read_bytes())
        ids = set()
        refs = set()
        for node in xml.iter():
            tag = node.tag.rsplit("}", 1)[-1]
            assert tag not in {"script", "foreignObject", "image"}, (file, tag)
            if "id" in node.attrib:
                assert node.attrib["id"] not in ids, (file, node.attrib["id"])
                ids.add(node.attrib["id"])
            for name, value in node.attrib.items():
                assert not name.lower().startswith("on"), (file, name)
                if name.endswith("href"):
                    assert value.startswith("#"), (file, value)
                    refs.add(value[1:])
                refs.update(re.findall(r"url\(#([^)]+)\)", value))
        assert refs <= ids, (file, refs - ids)
    print(
        f"OK · {len(assets)} SVGs · {len(readme.sources)} README image paths · four contact targets · arcade link · deterministic data art and preview"
    )


if __name__ == "__main__":
    check()
