"""Small shared primitives for standalone, script-free SVGs."""

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SANS = "Inter,Segoe UI,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,Liberation Mono,monospace"
BLUE, ICE, TEXT, MUTED = "#67b5ff", "#a7d5ff", "#e6edf3", "#a5b7cb"
PANEL, BORDER = "#0e1724", "#293a50"


def svg(w, h, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="title">\n'
        f'<title id="title">{escape(title)}</title>\n{body}\n</svg>\n'
    )


def txt(x, y, value, size, *, color=TEXT, font=SANS, anchor="start", weight=400, extra=""):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" {extra}>{escape(str(value))}</text>'
    )


def box(w, h, radius=14, fill=PANEL, stroke=BORDER):
    return (
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}"/>'
    )


def write_asset(path, data):
    dest = ROOT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(data, encoding="utf-8", newline="\n")


MOTION_STYLE = """<style>
.still { display:none }
@media (prefers-reduced-motion: reduce) {
  .motion { display:none } .still { display:inline }
}
</style>"""
