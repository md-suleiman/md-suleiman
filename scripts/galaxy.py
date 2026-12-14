"""Draw the date layer over a reusable spiral disk. Only standard library at runtime."""

import base64
import json
import math
import random
from datetime import date, timedelta
from functools import lru_cache

from cards import period
from svg import MONO, ROOT, svg, txt

ART = ROOT / "artwork" / "galaxy"
VARIANTS = {
    f"galaxy-{theme}{suffix}.svg": (theme == "light", suffix != "")
    for theme in ("dark", "light")
    for suffix in ("", "-compact")
}


@lru_cache(maxsize=1)
def orbits(length=365):
    """Assign repeatable angular slots independent of counts or current window."""
    rng = random.Random(953174)
    points = []
    for i in range(length):
        for attempt in range(2048):
            if i % 4 and attempt < 13:
                # Keep short runs of neighboring days close enough to form asterisms.
                a, b = points[-1]
                x, y = rng.gauss(a, 0.080), rng.gauss(b, 0.12)
            else:
                r = math.sqrt(rng.uniform(0.041, 0.93))
                angle = 4.36 * math.log((r + 0.22) / 1.11) - 0.12
                angle += rng.choice((0, math.pi)) + rng.gauss(
                    0, 0.34 if attempt < 18 else 1.1
                )
                x, y = r * math.cos(angle), r * math.sin(angle)
            if not 0.195 < math.hypot(x, y) < 0.975:
                continue
            if all((x - a) ** 2 + (0.50 * (y - b)) ** 2 > 0.038**2 for a, b in points):
                points.append((x, y))
                break
        else:
            raise RuntimeError("Could not place the full orbit")
    return tuple(points)


@lru_cache(maxsize=2)
def texture(compact):
    filename = "disk-compact.webp" if compact else "disk.webp"
    return base64.b64encode((ART / filename).read_bytes()).decode("ascii")


DEFS = """
<style>
@keyframes orbit { from {transform:rotate(-4deg)} to {transform:rotate(4deg)} }
@keyframes cloud { from {transform:translate(-8px,-4px);opacity:.29} to {transform:translate(9px,3px);opacity:.65} }
@keyframes glint { from {opacity:.78} to {opacity:1} }
@keyframes echo {0%,100% {opacity:.95;transform:scale(.90)} 50% {opacity:.36;transform:scale(1.22)}}
.disc {animation:orbit 36s ease-in-out -18s infinite alternate}
.stars {animation:orbit 29s ease-in-out -14.5s infinite alternate}
.cloud {animation:cloud 14s ease-in-out -7s infinite alternate}
.tw {animation:glint 3.7s ease-in-out infinite alternate}
.pulse {animation:echo 4.8s ease-in-out infinite}
@media (prefers-reduced-motion:reduce){.disc,.stars,.cloud,.tw,.pulse {animation:none}}
</style>
<defs>
<radialGradient id="shine">
<stop stop-color="#fff"/><stop offset=".12" stop-color="#a2e3ff" stop-opacity=".95"/>
<stop offset=".24" stop-color="#33aeff" stop-opacity=".61"/>
<stop offset=".52" stop-color="#1989ff" stop-opacity=".19"/>
<stop offset="1" stop-color="#1372ff" stop-opacity="0"/>
</radialGradient>
<radialGradient id="mist">
<stop stop-color="#50adff" stop-opacity=".48"/><stop offset="1" stop-color="#296cff" stop-opacity="0"/>
</radialGradient>
<g id="quiet"><circle r="1.65" fill="#061320" stroke="#8fcaff" stroke-width=".9" opacity=".70"/></g>
<g id="lit">
<circle r="15.8" fill="url(#shine)"/>
<path d="M0 -11L.72 -.65L8.5 0L.72 .65L0 11L-.72 .65L-8.5 0L-.72 -.65Z" fill="#bdeaff" stroke="currentColor" stroke-width=".32"/>
<circle r="2.25" fill="#f9fdff" stroke="currentColor" stroke-width=".55"/>
</g>
<g id="today" fill="none"><circle r="10" stroke="#071931" stroke-width="3" opacity=".75"/>
<circle r="10" stroke="#9ce8ff" stroke-width="1.35"/></g>
</defs>"""


def plane(css, content, inclination, ratio):
    # Orbit in the galaxy's own plane, then project back into the same camera.
    return (
        f'<g transform="rotate({inclination}) scale(1 {ratio})"><g class="{css}">'
        f'<g transform="scale(1 {1 / ratio:.7f}) rotate({-inclination})">{content}</g></g></g>'
    )


def scale(count):
    return 0.57 + math.log2(1 + count) * 0.195


def nodes(data, radius, tilt, ratio, compact):
    start = date.fromisoformat(data["from"])
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    quiet, active, pulse, links = [], [[] for _ in range(5)], [], []
    last = None
    points = orbits(len(data["daily_counts"]))
    for i, n in enumerate(data["daily_counts"]):
        day = start + timedelta(days=i)
        slot = day.toordinal() % len(points)
        a, b = points[slot]
        x = radius * (a * c - ratio * b * s)
        y = radius * (a * s + ratio * b * c)
        pos = f"translate({x:.2f} {y:.2f})"
        if n and last:
            u, v = last
            if math.hypot(x - u, y - v) < 0.19 * radius:
                links.append(f"M{u:.2f} {v:.2f}L{x:.2f} {y:.2f}")
        last = (x, y) if n else None
        size = scale(n) if n else 1
        if compact and n:
            size *= 0.82
        icon = "lit" if n else "quiet"
        group = active[(slot * 3) % 5] if n else quiet
        group.append(
            f'<g data-date="{day}" data-count="{n}" transform="{pos}">'
            f"<title>{day} · {n} contribution{'s' if n != 1 else ''}</title>"
            f'<use href="#{icon}" transform="scale({size:.3f})"/></g>'
        )
        if str(day) == data["as_of_date"]:
            pulse.append(
                f'<g id="open-day" transform="{pos}"><g class="pulse"><use href="#today"/></g></g>'
            )
    line = f'<path d="{"".join(links)}" fill="none" stroke="#8ad8ff" stroke-opacity=".42" stroke-width=".85"/>'
    clusters = "".join(
        f'<g class="tw" style="animation-delay:-{i * 1.4:.1f}s">{"".join(group)}</g>'
        for i, group in enumerate(active)
    )
    return line + "".join(quiet) + clusters + "".join(pulse)


def legend(data, light, compact, w, h):
    ink = "#365373" if light else "#b0c9e8"
    bg = "#f6f9ff" if light else "#09121f"
    y = h - (27 if compact else 26)
    size = 17 if compact else 14
    body = [
        f'<rect y="{h - (85 if compact else 54)}" width="{w}" height="90" fill="{bg}"/>'
    ]
    body.append(f'<g color="{"#125b9e" if light else "#75d6ff"}">')
    body.append(
        txt(
            w / 2 if compact else 24,
            h - 56 if compact else y + 5,
            period(data),
            size - 1,
            font=MONO,
            color=ink,
            anchor="middle" if compact else "start",
        )
    )
    body.append(
        txt(
            21 if compact else 462, y + 5, "Daily activity", size, color=ink, weight=500
        )
    )
    x = 151 if compact else 600
    for number in (0, 1, 5, 20):
        icon = "lit" if number else "quiet"
        k = scale(number) if number else 1.65
        body.append(
            f'<use href="#{icon}" transform="translate({x} {y}) scale({k:.2f})"/>'
        )
        body.append(txt(x + 15, y + 5, str(number), size, color=ink))
        x += 55 if compact else 61
    if data["through"] == data["as_of_date"]:
        body.append(
            f'<use href="#today" transform="translate({x + 15} {y}) scale(.81)"/>'
        )
        body.append(txt(x + 32, y + 5, "Today", size, color=ink))
    return "".join(body) + "</g>"


@lru_cache(maxsize=4)
def galaxy(snapshot, light, compact):
    data = json.loads(snapshot)
    w, frame, radius, tilt, ratio = (
        (500, 362, 228, -19, 0.68) if compact else (960, 464, 438, -13, 0.455)
    )
    h = frame + (85 if compact else 54)
    border = "#c3d3e6" if light else "#26364a"
    disk = (
        f'<image x="{-w / 2}" y="{-frame / 2}" width="{w}" height="{frame}" '
        f'preserveAspectRatio="none" href="data:image/webp;base64,{texture(compact)}"/>'
    )
    mist = (
        f'<g transform="rotate({tilt}) scale({radius / 400:.3f})"><g class="cloud" fill="url(#mist)">'
        '<ellipse rx="134" ry="45" cx="-184" cy="56"/>'
        '<ellipse rx="105" ry="49" cx="208" cy="-64"/>'
        '<ellipse rx="82" ry="31" cx="2" cy="1"/></g></g>'
    )
    body = [
        DEFS,
        f'<clipPath id="frame"><rect width="{w}" height="{h}" rx="15"/></clipPath>',
        '<g clip-path="url(#frame)" color="#75d6ff">',
        f'<rect width="{w}" height="{h}" fill="#020610"/>',
        f'<g transform="translate({w / 2} {frame / 2})">',
        plane("disc", disk, tilt, ratio),
        mist,
        plane("stars", nodes(data, radius, tilt, ratio, compact), tilt, ratio),
        "</g>",
        legend(data, light, compact, w, h),
        "</g>",
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15" fill="none" stroke="{border}"/>',
    ]
    return svg(
        w,
        h,
        f"Contribution Galaxy · {period(data)} · {sum(data['daily_counts'])} contributions. "
        "Each ring is an inactive day. Larger four-point stars indicate more contributions. "
        "The dust and tiny pinpoints are decorative.",
        "\n".join(body),
    ).encode()


if __name__ == "__main__":
    import sys
    from pathlib import Path
    from refresh import validate

    raw, dest = Path(sys.argv[1]).read_bytes(), Path(sys.argv[2])
    validate(json.loads(raw))
    dest.mkdir(exist_ok=True, parents=True)
    for name, args in VARIANTS.items():
        (dest / name).write_bytes(galaxy(raw, *args))
