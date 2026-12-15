"""Script-free artwork. Reuses the profile's public snapshot, disk and SVG helpers."""

import calendar
import json
import math
from bisect import bisect_left
from datetime import date, timedelta
from functools import lru_cache
from html import escape

from galaxy import texture, plane
from refresh import validate
from svg import svg, txt, MONO

VARIANTS = {
    f"galaxy-timeline-{theme}{suffix}.svg": (theme == "light", bool(suffix))
    for theme in ("dark", "light")
    for suffix in ("", "-compact")
}
STYLE = """<style>
@keyframes orbit{from{transform:rotate(-2.6deg)}to{transform:rotate(2.6deg)}}
@keyframes glisten{from{opacity:.51}to{opacity:1}}
@keyframes breathe{from{opacity:.35;transform:translate(-6px,2px)}to{opacity:.86;transform:translate(5px,-3px)}}
@keyframes ripple{0%,100%{opacity:.82;transform:scale(.84)}50%{opacity:.26;transform:scale(1.24)}}
@keyframes flow{0%{stroke-dashoffset:0;opacity:0}9%,90%{opacity:.94}100%{stroke-dashoffset:-1000;opacity:0}}
.disk{animation:orbit 39s ease-in-out -19.5s infinite alternate}
.cloud{animation:breathe 12s ease-in-out -6s infinite alternate}
.glint{animation:glisten 3.8s ease-in-out infinite alternate}
.pulse{animation:ripple 4.8s ease-in-out infinite}
.trace{animation:flow 36s linear -5s infinite}
.month{paint-order:stroke;stroke:#02091a;stroke-width:3.6px;stroke-opacity:.58;stroke-linejoin:round}
@media(prefers-reduced-motion:reduce){*{animation:none!important}.trace{opacity:0}}
</style>"""
LIGHT = """<radialGradient id="blend" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1"><stop stop-color="white" stop-opacity="0"/><stop offset="1" stop-color="white"/></radialGradient>
<radialGradient id="rim" r=".68">
<stop offset=".16" stop-color="#000818" stop-opacity="0"/>
<stop offset=".65" stop-color="#01071a" stop-opacity=".36"/>
<stop offset="1" stop-color="#01050e" stop-opacity=".86"/></radialGradient>
<radialGradient id="mist">
<stop stop-color="#4195ff" stop-opacity=".36"/>
<stop offset="1" stop-color="#0062ff" stop-opacity="0"/></radialGradient>
<radialGradient id="heat">
<stop stop-color="#f4fcff" stop-opacity=".66"/><stop offset=".23" stop-color="#dbf5ff" stop-opacity=".23"/>
<stop offset="1" stop-color="#68adff" stop-opacity="0"/></radialGradient>
<radialGradient id="pool">
<stop stop-color="#001333" stop-opacity=".95"/><stop offset=".43" stop-color="#010a21" stop-opacity=".75"/>
<stop offset="1" stop-color="#020715" stop-opacity="0"/></radialGradient>
<radialGradient id="glow">
<stop stop-color="#f6ffff"/><stop offset=".095" stop-color="#99efff"/>
<stop offset=".19" stop-color="#45cbff" stop-opacity=".76"/>
<stop offset=".35" stop-color="#139bff" stop-opacity=".46"/>
<stop offset=".57" stop-color="#0873ff" stop-opacity=".18"/>
<stop offset="1" stop-color="#045fff" stop-opacity="0"/></radialGradient>
<linearGradient id="silk" x1="0" x2="1" y1="1" y2=".05">
<stop stop-color="#478eff"/><stop offset=".27" stop-color="#8fcaff"/>
<stop offset=".49" stop-color="#c6e3ff"/><stop offset=".73" stop-color="#81c3ff"/>
<stop offset="1" stop-color="#54adff"/></linearGradient>
<g id="flare">
<circle r="13" fill="url(#glow)"/>
<path fill="#b1f1ff" d="M0-8Q.35-.44 5.9 0Q.35.44 0 8Q-.35.44-5.9 0Q-.35-.44 0-8"/>
</g>
<g id="core">
<path fill="#edfeff" d="M0-5.4Q.41-.62 3.76 0Q.41.62 0 5.4Q-.41.62-3.76 0Q-.41-.62 0-5.4"/>
<circle r="1.37" fill="#fff"/></g>"""


def dates(data):
    first = date.fromisoformat(data["from"])
    return [(first + timedelta(days=i), n) for i, n in enumerate(data["daily_counts"])]


class Spiral:
    def __init__(self, compact, days):
        self.small = compact
        self.w, self.h = (390, 319) if compact else (960, 410)
        self.cx, self.cy = self.w * (0.486 if compact else 0.49), self.h * 0.525
        self.rx, self.ry = (161, 119) if compact else (429, 163)
        self.slope = 0.152 if compact else 0.114
        self.phase = 0.332 if compact else 0.338
        # Ease through the ends of the ellipse so a run of days stays legible.
        # Preserve the calendar's half-turns and distribute time independently of activity.
        self.times = []
        for k in range(4):
            start = k / 4
            arc = [0]
            last = self.project(start)
            for j in range(1, 257):
                q = self.project(start + j / 1024)
                arc.append(arc[-1] + math.dist(last, q))
                last = q
            # Keep the curve and its endpoints fixed as GitHub adds dates.
            slots = (days - 1) // 4 + int(k < (days - 1) % 4)
            for i in range(slots):
                u = i / slots
                if k == 3:
                    # Leave optical room for the pulse and the most recent few dates.
                    boost = 0.089 if compact else 0.045
                    u -= (
                        boost * u**7 * (1 - u**6)
                        + (0.014 if compact else 0.007) * u**55
                    )
                j = max(1, bisect_left(arc, arc[-1] * u))
                v = (j - 1 + (arc[-1] * u - arc[j - 1]) / (arc[j] - arc[j - 1])) / 256
                self.times.append(start + (0.90 * v + 0.10 * u) / 4)
        self.times.append(1)
        self.xy = [self.project(t) for t in self.times]
        self.scale = 0.676 if compact else 1

    def project(self, t):
        a = self.phase + 4 * math.pi * t + (0.152 if self.small else 0.095) * t**18
        # Gentle asymmetric opening, like the luminous lanes surrounding the nucleus.
        r = (
            0.190
            + 0.81 * t
            + 0.014 * math.sin(a * 2 + 0.5)
            - 0.011 * math.cos(a * 3 - 1.2)
        )
        x = self.rx * r * math.cos(a)
        y = self.ry * r * math.sin(a)
        return (self.cx + x, self.cy + y - self.slope * x)

    def curve(self):
        # Cubic Hermite approximation, compact even at desktop scale.
        def pt(t, span=0):
            x, y = self.project(t)
            if span:
                x0, y0 = self.project(t - 0.00001)
                x1, y1 = self.project(t + 0.00001)
                x += (x1 - x0) * span / 0.00002
                y += (y1 - y0) * span / 0.00002
            return f"{x:.2f} {y:.2f}"

        n = 36
        return (
            "M"
            + pt(0)
            + "".join(
                "C"
                + pt(k / n, 1 / (3 * n))
                + " "
                + pt((k + 1) / n, -1 / (3 * n))
                + " "
                + pt((k + 1) / n)
                for k in range(n)
            )
        )


@lru_cache(maxsize=2)
def layout(compact, days=365):
    return Spiral(compact, days)


@lru_cache(maxsize=2)
def atmosphere(s):
    disk = f'<image x="{-s.w * 0.535:.2f}" y="{-s.h * 0.552:.2f}" width="{s.w * 1.07:.2f}" height="{s.h * 1.104:.2f}" preserveAspectRatio="none" href="data:image/webp;base64,{texture(s.small)}"/>'
    tilt, ratio = (-19, 0.68) if s.small else (-13, 0.455)
    return (
        f'<g transform="translate({s.cx:.2f} {s.cy:.2f})" opacity=".91">'
        + plane("disk", disk, tilt, ratio)
        + f'<g transform="rotate({tilt}) scale({0.52 if s.small else 1})">'
        '<g class="cloud" fill="url(#mist)"><ellipse cx="-203" cy="66" rx="160" ry="49"/>'
        '<ellipse cx="234" cy="-60" rx="152" ry="61"/>'
        '<ellipse cx="-105" cy="-57" rx="100" ry="33"/></g>'
        '<ellipse fill="url(#heat)" rx="95" ry="39"/>'
        '<ellipse fill="url(#heat)" rx="37" ry="10" opacity=".53"/>'
        "</g></g>"
        f'<rect width="{s.w}" height="{s.h}" fill="url(#rim)"/>'
    )


def filaments(s):
    # Faint, tapered wisps just off the orbit. Like the dust, they encode no dates.
    strands = []
    for start, end, spread, width, ink, op in [
        (0.018, 0.217, 4, 1.15, "#79c1ff", 0.30),
        (0.245, 0.43, -6, 2.1, "#85cdff", 0.21),
        (0.42, 0.66, 7, 1.55, "#7fb5ff", 0.19),
        (0.56, 0.79, -4, 1.4, "#56adff", 0.25),
        (0.725, 0.914, 6, 1.4, "#65adff", 0.22),
        (0.834, 0.970, -4, 0.95, "#6abaff", 0.34),
    ]:
        ps = []
        for j in range(21):
            t = start + (end - start) * j / 20
            x, y = s.project(t)
            u, v = s.project(t + 0.0001)
            length = math.hypot(v - y, u - x)
            f = math.sin(math.pi * j / 20) ** 2 * s.scale
            ps.append((x, y, (v - y) * f / length, (x - u) * f / length))
        edge = []
        for side in (1, -1):
            for x, y, nx, ny in ps[::side]:
                d = spread + side * width * 0.5
                edge.append(f"{x + nx * d:.1f} {y + ny * d:.1f}")
        strands.append(f'<path d="M{"L".join(edge)}Z" fill="{ink}" opacity="{op}"/>')
    return "".join(strands)


@lru_cache(maxsize=2)
def trail(s):
    # The illuminated thread and its moving highlights share a single trajectory.
    out = ['<g fill="none" stroke-linecap="round" mask="url(#taper)">']
    for width, ink, alpha in [
        (16, "#061436", 0.10),
        (8, "#1267e4", 0.11),
        (4, "#479fff", 0.14),
        (2.45, "#041436", 0.54),
        (1.06, "url(#silk)", 0.71),
    ]:
        out.append(
            f'<use href="#arc" stroke="{ink}" stroke-width="{width * (0.85 if s.small else 1):.2f}" opacity="{alpha}"/>'
        )
    out.append('</g><g fill="none">')
    for length, opacity, width in [
        (46, 0.21, 2.85),
        (28, 0.38, 1.7),
        (13, 0.55, 1.48),
        (4, 0.97, 1.5),
    ]:
        out.append(
            f'<g opacity="{opacity}"><use href="#arc" class="trace" stroke-linecap="butt" stroke="#c3f6ff" stroke-width="{width}" stroke-dasharray="0 {46 - length} {length} 1054"/></g>'
        )
    return filaments(s) + "".join(out) + "</g>"


def star(x, y, scale, kind="core", attrs=""):
    return f'<use href="#{kind}" transform="translate({x:.2f} {y:.2f}) scale({scale:.3f})"{attrs}/>'


def stellar_size(n):
    return 0.57 + 0.252 * math.log2(1 + n)


def stellar_light(n):
    return 0.57 + 0.43 * (1 - 1 / (1 + n * 0.35))


def stars(s, entries):
    # One path holds the dim days. Only four groups of halos animate.
    # Star cores are stable even when the halo is at minimum brightness.
    quiet, active, glow = [], [], [[] for _ in range(4)]
    for i, ((d, n), (x, y)) in enumerate(zip(entries, s.xy)):
        if n == 0:
            quiet.append(f"M{x:.1f} {y:.1f}h.01")
            continue
        scale = s.scale * stellar_size(n)
        light = stellar_light(n)
        glow[i % 4].append(star(x, y, scale, "flare", f' opacity="{light:.3f}"'))
        active.append(
            star(
                x,
                y,
                scale,
                "core",
                f' opacity="{light:.3f}" data-date="{d}" data-count="{n}"',
            )
        )
    dim = (
        f'<path id="quiet" d="{"".join(quiet)}" fill="none" stroke="#bee1ff" stroke-width="{0.88 if s.small else 1.19}" stroke-opacity=".32" stroke-linecap="round"/>'
        if quiet
        else ""
    )
    return (
        dim
        + "".join(
            f'<g class="glint" style="animation-delay:-{k * 1.86:.2f}s">{"".join(group)}</g>'
            for k, group in enumerate(glow)
        )
        + "".join(active)
    )


def month_groups(days):
    groups = {}
    for i, d in enumerate(days):
        groups.setdefault((d.year, d.month), []).append(i)
    return list(groups.items())[-12:]


def positions(s, groups):
    # The opening partial month can also be the last, current month.
    # Its dates still appear on the inner tail, but its label occurs only once.
    for (_, m), slots in groups:
        middle = round((slots[0] + slots[-1]) * 0.5)
        x, y = s.xy[middle]
        tangent = (
            math.atan2(
                s.xy[middle + 1][1] - s.xy[middle - 1][1],
                s.xy[middle + 1][0] - s.xy[middle - 1][0],
            )
            if 0 < middle < len(s.xy) - 1
            else 0
        )
        nx, ny = math.sin(tangent), -math.cos(tangent)
        dx = (26 if s.small else 32) * nx
        dy = (19 if s.small else 23) * ny
        # Keep the outer months clear of the date range and the endpoint label
        # even on the first and last days of each calendar month.
        if slots[-1] == len(s.xy) - 1:
            if s.small:
                dx, dy = 34 if y > 184 else 26, min(-2, 190 - y)
            else:
                dx, dy = (49, -1) if y > 222 else (32, min(-3, dy))
        left, top = x + dx, y + dy
        if s.small:
            left = min(left, s.w - 21)
            tx, ty = s.xy[-1]
            if abs(ty + 17 - top) < 23 and tx - 43 < left < tx:
                if top < ty + 5:
                    top = ty - 7
                    left = max(left, 303)
                else:
                    left = tx - 43
                    top = max(top, 216)
        elif left > 685:
            top = max(top, 53)
        yield m, left, top, slots


def labels(s, entries):
    layers = []
    for m, x, y, slots in positions(s, month_groups(d for d, n in entries)):
        layers.append(caption(s, m, x, y, any(entries[i][1] for i in slots)))
    return "".join(layers)


def caption(s, m, x, y, busy):
    height = 14.5 if s.small else 16.5
    return (
        f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{height * 2.35:.1f}" ry="{height * 1.22:.1f}" fill="url(#pool)" opacity=".84"/>'
        + txt(
            round(x, 1),
            round(y + height * 0.33, 1),
            calendar.month_abbr[m],
            height,
            anchor="middle",
            color="#f0f8ff" if busy else "#b8d4ee",
            weight=600 if busy else 500,
            extra='class="month"',
        )
    )


def pulse_ring(x, y, scale):
    return (
        f'<g transform="translate({x:.2f} {y:.2f}) scale({scale})">'
        '<circle r="8" class="pulse" fill="none" stroke="#8ceaff" stroke-width="1.45"/>'
        "</g>"
    )


def beacon(s):
    x, y = s.xy[-1]
    return (
        pulse_ring(x, y, 0.79 if s.small else 1)
        + txt(
            round(x, 1),
            round(y + (22 if s.small else 28), 1),
            "Today",
            14 if s.small else 16,
            color="#87dbff",
            weight=600,
            anchor="middle",
            extra='class="month"',
        )
    )


def legend(s, current):
    # Sample the same logarithmic scale as the spiral. No sample is a date.
    scale = 0.86 if s.small else 0.90
    # Pin the right edge to the header inset, even when Today is unavailable.
    right = s.w - (15 if s.small else 25)
    origin = right - (154 if current else 53) * scale
    center = s.h - (20 if s.small else 25)

    def label(x, text):
        return txt(x, 5, text, 15.5, color="#a5c3e3", weight=500, anchor="middle")

    marks = [
        f'<g id="legend" transform="translate({origin:.2f} {center}) scale({scale})">',
        '<defs><path id="spark" d="M0-1Q.18-.18 1 0Q.18.18 0 1Q-.18.18-1 0Q-.18-.18 0-1Z"/></defs>',
        "<g>",
        label(-135, "Less"),
    ]
    for x, n, color in [(-96, 1, "#5899d5"), (-68, 3, "#78bbff"),
                        (-38, 7, "#a1d7ff"), (-5, 15, "#e5f6ff")]:
        if n == 15:
            marks.append(f'<rect x="{x - 17}" y="-17" width="34" height="34" fill="url(#glow)" opacity=".63"/>')
        marks.append(star(x, 0, 6.6 * stellar_size(n), "spark",
                          f' fill="{color}" opacity="{stellar_light(n):.3f}"'))
    marks.extend([label(34, "More"), "</g>"])
    if current:
        marks.extend([
            '<path d="M68-10V10" stroke="#364f6c" stroke-width="1.2"/>',
            star(94, 0, 7, "spark", ' fill="#d9eeff"'),
            pulse_ring(94, 0, 1.28),
            label(132, "Today"),
        ])
    return "".join(marks) + "</g>"


def framing(s, entries, current):
    x, y = (15, 25) if s.small else (25, 32)
    left, right = entries[0][0], entries[-1][0]
    period = f"{left.day} {left:%b %Y} – {right.day} {right:%b %Y}"
    return (
        txt(
            x,
            y,
            "Daily contributions",
            14.7 if s.small else 17.5,
            color="#eaf4ff",
            weight=600,
        )
        + txt(
            s.w - x,
            y,
            period,
            13.1 if s.small else 14,
            font=MONO,
            color="#c3d6ea",
            anchor="end",
        )
        + legend(s, current)
    )


@lru_cache(maxsize=4)
def timeline(snapshot, light, compact):
    data = json.loads(snapshot)
    validate(data)
    s = layout(compact, len(data["daily_counts"]))
    entries = dates(data)
    r = 11 if compact else 14
    edge = "#bacce3" if light else "#273b54"
    current = data["through"] == data.get("as_of_date")
    metadata = {
        "from": data["from"],
        "through": data["through"],
        "daily_counts": data["daily_counts"],
    }
    body = [
        STYLE,
        "<defs>" + LIGHT,
        f'<path id="arc" pathLength="1000" d="{s.curve()}"/>',
        f'<radialGradient id="origin" href="#blend" cx="{s.xy[0][0]:.1f}" cy="{s.xy[0][1]:.1f}" r="{18 if compact else 35}"/>',
        f'<mask id="taper"><rect width="{s.w}" height="{s.h}" fill="url(#origin)"/></mask>',
        f'<clipPath id="view"><rect width="{s.w}" height="{s.h}" rx="{r}"/></clipPath></defs>',
        "<metadata>"
        + escape(json.dumps(metadata, separators=(",", ":")))
        + "</metadata>",
        '<g clip-path="url(#view)">',
        f'<rect width="{s.w}" height="{s.h}" fill="#020611"/>',
        atmosphere(s),
        trail(s),
        stars(s, entries),
        labels(s, entries),
        beacon(s) if current else "",
        framing(s, entries, current),
        "</g>",
        f'<rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="{r}" fill="none" stroke="{edge}"/>',
    ]
    title = (
        f"Daily GitHub contributions from {data['from']} to {data['through']} UTC. "
        "Follow the spiral clockwise from the center. Each star on the spiral is one active day. "
        "Larger, brighter stars mean more contributions. "
        "The faint dust behind the path is decorative."
    )
    return svg(s.w, s.h, title, "\n".join(body)).encode()
