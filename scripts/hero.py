"""Original horizon artwork and a three-line, monospaced typewriter score."""

import random

from svg import BLUE, ICE, MONO, MOTION_STYLE, svg, txt, write_asset

PHRASES = [
    "building what's next...",
    "breaking things to make them better...",
    "turning ideas into reality...",
]


def animation(attribute, points, duration):
    times = ";".join(f"{t / duration:.6f}" for t, _ in points)
    values = ";".join(str(v) for _, v in points)
    return (
        f'<animate attributeName="{attribute}" values="{values}" keyTimes="{times}" '
        f'calcMode="discrete" dur="{duration:.3f}s" repeatCount="indefinite"/>'
    )


def typewriter(cx, y, size):
    # Enter the loop on a readable first phrase. Its typing pass completes the loop.
    cell = size * 0.601
    t = 0.0
    schedule = []
    current = 0
    n = len(PHRASES[current])

    def key():
        schedule.append((t, current, n))

    key()
    for nxt in (1, 2, 0):
        t += 2.65
        for n in range(len(PHRASES[current]) - 1, -1, -1):
            key()
            t += 0.048
        t += 0.33
        current = nxt
        for n in range(1, len(PHRASES[nxt]) + 1):
            key()
            t += 0.081 + 0.024 * (n % 3) + (0.09 if PHRASES[nxt][n - 1] == " " else 0)
    key()

    def width(characters):
        return round(characters * cell, 3)

    body = []
    for i, phrase in enumerate(PHRASES):
        points = [(s, width(n if active == i else 0)) for s, active, n in schedule]
        # Compress runs of identical width while keeping the final key at exactly 1.
        points = [
            p for j, p in enumerate(points) if j in (0, len(points) - 1) or p[1] != points[j - 1][1]
        ]
        left = cx - width(len(phrase)) / 2
        body.append(
            f'<clipPath id="line{i}"><rect x="{left}" y="{y - size - 2}" width="{points[0][1]}" height="{size + 8}">'
            + animation("width", points, t)
            + "</rect></clipPath>"
        )
        body.append(
            txt(
                left,
                y,
                phrase,
                size,
                color=ICE,
                font=MONO,
                extra=f'clip-path="url(#line{i})" textLength="{width(len(phrase))}" lengthAdjust="spacingAndGlyphs"',
            )
        )
    cursor = [(s, round(cx - width(len(PHRASES[a])) / 2 + width(n) + 2, 3)) for s, a, n in schedule]
    body.append(
        f'<rect x="{cursor[0][1]}" y="{y - size + 3}" width="2" height="{size}" fill="{BLUE}">'
        + animation("x", cursor, t)
        + '<animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;.46;.5;.96;1" dur="1.12s" repeatCount="indefinite"/></rect>'
    )
    return (
        '<g class="motion">'
        + "".join(body)
        + '</g><g class="still">'
        + txt(cx, y, PHRASES[0], size, font=MONO, color=ICE, anchor="middle")
        + "</g>"
    )


def scene():
    # Everything in this group is drawn in a 960 x 400 optical field.
    rng = random.Random(1407)
    body = [
        '<rect width="960" height="400" fill="url(#space)"/>',
        '<ellipse cx="685" cy="298" rx="430" ry="143" fill="url(#mist)"/>',
    ]
    for i in range(158):
        x, y = rng.randrange(9, 951), rng.randrange(40, 393)
        opacity = rng.uniform(0.16, 0.76) * (0.5 if 242 < x < 715 and 94 < y < 252 else 1)
        r = rng.choice([0.55, 0.65, 0.74, 0.9, 1.1])
        body.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#cce5ff" opacity="{opacity:.2f}"/>')
    for x, y in [(123, 136), (835, 107), (895, 227), (287, 68), (623, 120), (69, 264)]:
        body.append(
            f'<path d="M{x - 3} {y}h6m-3 -3v6" stroke="#abd9ff" stroke-width=".7" opacity=".7"/>'
        )
    # A projected orbital plane, slightly inclined like the ring around the avatar.
    for cx, cy, rx, ry, angle, opacity in [
        (480, 278, 449, 52, -12, 0.55),
        (505, 283, 507, 67, -12, 0.24),
        (537, 283, 544, 77, -12, 0.11),
    ]:
        body.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" transform="rotate({angle} {cx} {cy})" '
            f'fill="none" stroke="url(#orbit)" stroke-width="1" opacity="{opacity}"/>'
        )
    body.append('<g transform="rotate(-12 480 278)"><g class="motion">')
    for delay, rad in [(0, 2.5), (-26, 1.6), (-61, 2)]:
        body.append(
            f'<circle r="{rad}" fill="#9edcff"><animateMotion path="M31 278a449 52 0 1 0 898 0a449 52 0 1 0 -898 0" dur="88s" begin="{delay}s" repeatCount="indefinite"/></circle>'
        )
    body.append("</g></g>")
    # Narrow layers follow one continuous limb. The fill occludes the far rings.
    limb = "M-95 487C114 345 371 276 602 276S941 301 1080 348"
    body.append(f'<path d="{limb}V440H-95Z" fill="url(#ground)"/>')
    body.append(
        '<g clip-path="url(#planet)"><g mask="url(#cloud-mask)">'
        '<rect x="-60" y="254" width="1120" height="220" fill="#517ca2" filter="url(#clouds)" '
        'transform="rotate(-4 540 319)"/></g></g>'
    )
    for stroke, sw, opacity in [("#185fb6", 42, 0.16), ("#427dec", 18, 0.20), ("#6db9ff", 7, 0.26)]:
        body.append(
            f'<path d="{limb}" stroke="{stroke}" stroke-width="{sw}" opacity="{opacity}" fill="none" filter="url(#air)"/>'
        )
    body.append(f'<path d="{limb}" fill="none" stroke="url(#rim)" stroke-width="2.6"/>')
    body.append(
        '<ellipse cx="662" cy="278" rx="155" ry="24" fill="url(#sunrise)" transform="rotate(1.8 662 278)"/>'
    )
    # Surface strata are fine contours that disappear into the unlit hemisphere.
    for i in (1, 4, 9, 15):
        curve = f"M{-80 + i * 7} {474 + i * 3}Q{508 + i * 18} {151 + i * 6} {1060 + i * 6} {363 + i * 5}"
        body.append(
            f'<path d="{curve}" clip-path="url(#planet)" stroke="url(#strata)" fill="none" stroke-width=".7" opacity=".17"/>'
        )
    return "\n".join(body)


DEFS = """<linearGradient id="space" x2=".8" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#030711"/><stop offset=".63" stop-color="#081526"/><stop offset="1" stop-color="#0e2038"/></linearGradient>
<radialGradient id="mist"><stop stop-color="#204b7e" stop-opacity=".47"/><stop offset="1" stop-color="#12284a" stop-opacity="0"/></radialGradient>
<linearGradient id="orbit"><stop stop-color="#4d7da5"/><stop offset=".23" stop-color="#8ecfff"/><stop offset=".48" stop-color="#527798" stop-opacity=".18"/><stop offset=".78" stop-color="#75a0c9"/><stop offset="1" stop-color="#a2ddff"/></linearGradient>
<linearGradient id="ground" x2=".22" y2="1"><stop stop-color="#19395d"/><stop offset=".17" stop-color="#112844"/><stop offset=".63" stop-color="#081220"/><stop offset="1" stop-color="#040911"/></linearGradient>
<linearGradient id="rim"><stop stop-color="#203959"/><stop offset=".23" stop-color="#497da9"/><stop offset=".54" stop-color="#89ceff"/><stop offset=".68" stop-color="#d1eeff"/><stop offset=".81" stop-color="#65b4ff"/><stop offset="1" stop-color="#355675"/></linearGradient>
<linearGradient id="strata"><stop stop-color="#234568" stop-opacity=".1"/><stop offset=".6" stop-color="#6290b6"/><stop offset="1" stop-color="#162c42" stop-opacity=".2"/></linearGradient>
<radialGradient id="sunrise"><stop stop-color="#e1f6ff" stop-opacity=".72"/><stop offset=".1" stop-color="#c4edff" stop-opacity=".5"/><stop offset=".36" stop-color="#71bfff" stop-opacity=".19"/><stop offset="1" stop-color="#4098ff" stop-opacity="0"/></radialGradient>
<filter id="air" x="-15%" y="-50%" width="130%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>
<filter id="bloom" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
<filter id="clouds" x="0" y="0" width="100%" height="100%">
<feTurbulence type="fractalNoise" baseFrequency=".012 .085" numOctaves="4" seed="17" result="noise"/>
<feColorMatrix in="noise" type="matrix" values="0 0 0 0 .40  0 0 0 0 .57  0 0 0 0 .72  1.15 1.15 1.15 0 -1.47"/>
</filter><radialGradient id="cloud-fade" cx=".64" cy=".05" r=".8"><stop stop-color="white" stop-opacity=".75"/><stop offset=".6" stop-color="white" stop-opacity=".3"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient>
<mask id="cloud-mask" maskUnits="userSpaceOnUse" x="-50" y="260" width="1100" height="200"><rect x="-50" y="260" width="1100" height="200" fill="url(#cloud-fade)"/></mask>
<clipPath id="planet"><path d="M-95 487C114 345 371 276 602 276S941 301 1080 348V440H-95Z"/></clipPath>"""


def hero(mobile):
    w, h = (420, 330) if mobile else (960, 384)
    bar = 32 if mobile else 37
    cx = w / 2
    greet, baseline, line = (116, 178, 210) if mobile else (121, 206, 244)
    size = 55 if mobile else 90
    scene_transform = "translate(-206 -2) scale(.88)" if mobile else "translate(0 16)"
    title_width = 300 if mobile else 478
    name = (
        f'<text x="{cx}" y="{baseline}" text-anchor="middle" fill="#f0f6ff" '
        f'font-family="Inter,Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="800" '
        f'textLength="{title_width}" lengthAdjust="spacingAndGlyphs" letter-spacing="-2.8">SULEIMAN<tspan fill="#67b5ff">.</tspan></text>'
    )
    body = [
        MOTION_STYLE,
        f'<defs>{DEFS}<clipPath id="frame"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14"/></clipPath></defs>',
        '<g clip-path="url(#frame)">',
        f'<g transform="{scene_transform}">{scene()}</g>',
        f'<rect width="{w}" height="{bar}" fill="#101a29" fill-opacity=".96"/>',
        f'<path d="M0 {bar}.5H{w}" stroke="#2a394c"/>',
    ]
    for i, c in enumerate(("#e67c7c", "#e5bd70", "#79c69b")):
        body.append(f'<circle cx="{18 + i * 13}" cy="{bar / 2}" r="3.8" fill="{c}"/>')
    body.extend(
        [
            txt(
                cx,
                bar / 2 + 4,
                "suleiman@github ~",
                12,
                font=MONO,
                color="#b0c1d5",
                anchor="middle",
            ),
            f'<path d="m{w - 34} {bar / 2 - 4} 4 4-4 4m8 0h6" stroke="#8ba5c2" fill="none" stroke-width="1.5"/>',
            txt(21, bar + 27, "$ whoami", 12, font=MONO, color="#9cb8d4"),
            txt(
                cx,
                greet,
                "HELLO, WORLD.",
                12 if mobile else 14,
                font=MONO,
                color="#98caff",
                anchor="middle",
                extra='letter-spacing="3.6"',
            ),
            f'<g opacity=".20" filter="url(#bloom)">{name}</g>',
            name,
            typewriter(cx, line, 16.5 if mobile else 18),
        ]
    )
    for x, direction in [(18, 1), (w - 18, -1)]:
        body.append(
            f'<path d="M{x} {h - 29}v11h{direction * 11}" stroke="#7294b4" stroke-opacity=".64" fill="none"/>'
        )
    body.append(
        f'</g><rect x=".7" y=".7" width="{w - 1.4}" height="{h - 1.4}" rx="14" fill="none" stroke="#33465d" stroke-width="1.4"/>'
    )
    return svg(
        w,
        h,
        "Suleiman. An electric-blue orbital horizon beneath a terminal window.",
        "\n".join(body),
    )


if __name__ == "__main__":
    for mobile in (False, True):
        write_asset(
            "assets/hero/" + ("terminal-compact.svg" if mobile else "terminal.svg"), hero(mobile)
        )
