"""Build the stack dock, social links, footer and hidden sprite from local sources."""

import re
import xml.etree.ElementTree as ET

from svg import BLUE, ICE, MONO, MOTION_STYLE, ROOT, box, svg, txt, write_asset

STACK = [
    ("c", "C"),
    ("cplusplus", "C++"),
    ("java", "Java"),
    ("python", "Python"),
    ("javascript", "JavaScript"),
    ("html5", "HTML5"),
    ("css3", "CSS3"),
    ("react", "React"),
    ("vitejs", "Vite"),
    ("reactrouter", "React Router"),
    ("nodejs", "Node.js"),
    ("express", "Express"),
    ("flask", "Flask"),
    ("fastapi", "FastAPI"),
    ("springboot", "Spring Boot"),
    ("leaflet", "Leaflet"),
    ("firebase", "Firebase"),
    ("sqlite", "SQLite"),
    ("postgresql", "PostgreSQL"),
    ("git", "Git"),
    ("github", "GitHub"),
    ("docker", "Docker"),
    ("maven", "Maven"),
    ("vercel", "Vercel"),
]


def logo(key):
    original = (ROOT / "assets/technologies/originals" / (key + ".svg")).read_text(encoding="utf8")
    root = ET.fromstring(original)
    # Each original keeps its paths and gradients, with private IDs inside the sheet.
    for node in root.iter():
        for attr, value in list(node.attrib.items()):
            if attr == "id":
                node.set(attr, key + "-" + value)
            elif attr.endswith("href") and value.startswith("#"):
                node.set(attr, "#" + key + "-" + value[1:])
            else:
                node.set(attr, re.sub(r"url\(#([^)]+)\)", rf"url(#{key}-\1)", value))
    root.attrib.update(x="0", y="0", width="34", height="34")
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    if key == "springboot":
        root.set("fill", "#6db33f")
    if key in {"github", "flask", "express", "vercel"}:
        root.set("fill", "#e8eef5")
        for node in root.iter():
            if node.get("fill") in {"#010101", "#181616", "#000", "#000000"}:
                node.set("fill", "#e8eef5")
    if key == "reactrouter":
        root.set("fill", "#e8eef5")
        for node in root.iter():
            if node.get("fill", "").lower() in {"#121212", "#000", "#000000"}:
                node.set("fill", "#e8eef5")
    return ET.tostring(root, encoding="unicode")


def dock(columns):
    side, gap = 80, 9
    rows = (len(STACK) + columns - 1) // columns
    body = []
    for i, (key, label) in enumerate(STACK):
        x, y = i % columns * (side + gap), i // columns * (side + gap)
        body.append(
            f'<g transform="translate({x} {y})">'
            + box(side, side, 11, fill="#101923", stroke="#293747")
            + '<g transform="translate(23 12)">'
            + logo(key)
            + "</g>"
            + txt(40, 65, label, 11.5, color="#cad7e4", anchor="middle", weight=500)
            + "</g>"
        )
    return svg(
        columns * (side + gap) - gap,
        rows * (side + gap) - gap,
        "Tech stack · " + ", ".join(label for _, label in STACK),
        "\n".join(body),
    )


SOCIALS = {
    "portfolio": (
        "Portfolio",
        77,
        '<circle cx="8" cy="8" r="6.4"/><ellipse cx="8" cy="8" rx="2.9" ry="6.4"/><path d="M2 8h12"/>',
    ),
    "linkedin": (
        "LinkedIn",
        77,
        '<rect x=".8" y=".8" width="14.4" height="14.4" rx="2" fill="#94c9ff" stroke="none"/><path fill="#101923" stroke="none" d="M3 6h2.3v7H3zm1.15-3.5a1.3 1.3 0 1 0 0 2.6 1.3 1.3 0 0 0 0-2.6zM7 6h2.2v1c.5-.8 1.2-1.2 2.2-1.2 2 0 2.6 1.2 2.6 3.3V13h-2.3V9.5c0-1.1-.2-1.7-1.2-1.7-.9 0-1.3.6-1.3 1.7V13H7z"/>',
    ),
    "instagram": (
        "Instagram",
        85,
        '<rect x="1.7" y="1.7" width="12.6" height="12.6" rx="3.7"/><circle cx="8" cy="8" r="3"/><circle cx="11.8" cy="4.5" r=".9" stroke="none" fill="#94c9ff"/>',
    ),
    "email": (
        "Email",
        60,
        '<rect x="1" y="3" width="14" height="10" rx="1.6"/><path d="m2 4 6 4.5L14 4"/>',
    ),
}


def social(label, width, icon):
    return svg(
        width,
        29,
        label,
        box(width, 29, 7, fill="#101923", stroke="#304054")
        + f'<g transform="translate(7 7) scale(.90)" fill="none" stroke="#94c9ff" stroke-width="1.4">{icon}</g>'
        + txt(26, 18.5, label, 11.3, weight=500),
    )


def invader():
    pattern = [
        "00100000100",
        "00010001000",
        "00111111100",
        "01101110110",
        "11111111111",
        "10111111101",
        "10100000101",
        "00011011000",
    ]
    blocks = []
    for y, row in enumerate(pattern):
        for x, bit in enumerate(row):
            if bit == "1":
                blocks.append(
                    f'<rect x="{11 + x * 3}" y="{15 + y * 3}" width="3" height="3" fill="{ICE if y < 4 else BLUE}"/>'
                )
    return svg(55, 55, "Ice-blue pixel invader", box(55, 55, 11) + "".join(blocks))


def footer(light):
    ink, muted, accent = (
        ("#233953", "#526780", "#2068a9") if light else ("#e0ebf6", "#9aaec4", BLUE)
    )
    body = [
        MOTION_STYLE,
        '<defs><linearGradient id="rail"><stop stop-color="#5088bd" stop-opacity="0"/>'
        '<stop offset=".5" stop-color="#5289bd"/><stop offset="1" stop-color="#5088bd" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="light"><stop stop-color="#67b5ff" stop-opacity="0"/><stop offset=".78" stop-color="#67b5ff"/>'
        '<stop offset="1" stop-color="#67b5ff" stop-opacity="0"/></linearGradient>'
        '<clipPath id="railclip"><rect x="28" y="75" width="404" height="2"/></clipPath></defs>',
        txt(
            230, 29, "Always learning. Always building.", 20, weight=600, anchor="middle", color=ink
        ),
        txt(230, 52, "Designed to stay curious.", 13, color=muted, anchor="middle"),
        '<rect x="28" y="75.5" width="404" height="1" fill="url(#rail)"/>',
        '<g class="motion" clip-path="url(#railclip)"><rect x="-90" y="75" width="84" height="2" fill="url(#light)">'
        '<animate attributeName="x" from="-90" to="465" dur="7.5s" repeatCount="indefinite"/></rect></g>',
        txt(
            228,
            106,
            "EOF",
            13,
            font=MONO,
            color=muted,
            anchor="middle",
            extra='letter-spacing="1.5"',
        ),
        f'<path class="motion" d="M244 108h8" stroke="{accent}" stroke-width="2"><animate attributeName="opacity" '
        'values="1;1;0;0;1" keyTimes="0;.47;.5;.94;1" dur="1.3s" repeatCount="indefinite"/></path>',
        f'<path class="still" d="M244 108h8" stroke="{accent}" stroke-width="2"/>',
    ]
    return svg(
        460, 117, "Always learning. Always building. Designed to stay curious. EOF_", "".join(body)
    )


if __name__ == "__main__":
    for cols, name in [(8, "dock"), (4, "dock-compact")]:
        write_asset(f"assets/technologies/{name}.svg", dock(cols))
    for key, values in SOCIALS.items():
        write_asset(f"assets/socials/{key}.svg", social(*values))
    write_asset("assets/easter-egg/invader.svg", invader())
    for light in (False, True):
        write_asset(
            "assets/footer/signature-" + ("light" if light else "dark") + ".svg", footer(light)
        )
