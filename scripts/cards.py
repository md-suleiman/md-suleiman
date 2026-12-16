"""Render a public activity ledger and a byte-weighted language distribution."""

from datetime import date

from svg import BLUE, ICE, MONO, MUTED, TEXT, box, svg, txt

COLORS = {
    "JavaScript": "#f1e05a",
    "Python": "#5598c5",
    "HTML": "#ef724e",
    "CSS": "#a384d3",
    "Java": "#d99a68",
    "TypeScript": "#548bc5",
    "C": "#8e9aac",
    "C++": "#f19aba",
    "Shell": "#89ba8b",
    "Other": "#8093a9",
}
ALTERNATES = ["#7bbeba", "#db99aa", "#b6b582", "#9ba4dc", "#ddba97"]


def period(data):
    start, end = [date.fromisoformat(data[k]) for k in ("from", "through")]
    return f"{start:%d %b %Y} – {end:%d %b %Y}"


def streaks(days, *, last_day_is_open=False):
    current = longest = 0
    # A reported zero today has no effect until the date closes. The calendar
    # and its total retain that exact zero. All completed zero dates break a run.
    streak_days = days[:-1] if last_day_is_open and days and days[-1] == 0 else days
    for count in streak_days:
        current = current + 1 if count else 0
        longest = max(longest, current)
    return sum(days), current, longest


def panel_header(title, symbol):
    return (
        f'<g transform="translate(22 21)" fill="none" stroke="{BLUE}" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round">{symbol}</g>'
        + txt(54, 36, title, 19, weight=600)
    )


def activity(data):
    body = [
        box(420, 266),
        panel_header(
            "GitHub activity",
            '<path d="M4 15V5m0 9c0-6 11-3 11-10"/><circle cx="4" cy="3" r="2"/><circle cx="4" cy="17" r="2"/><circle cx="15" cy="3" r="2"/>',
        ),
    ]
    rows = [
        ("Stars earned", "stars"),
        ("Public commits", "commits"),
        ("Pull requests", "pull_requests"),
        ("Issues", "issues"),
        ("Public repositories", "repositories"),
    ]
    for i, (label, key) in enumerate(rows):
        y = 78 + 38 * i
        body.append(txt(24, y, label, 15, color="#c7d5e3"))
        body.append(
            txt(395, y, f"{data[key]:,}", 17, anchor="end", color=ICE, font=MONO, weight=600)
        )
        if i < 4:
            body.append(f'<path d="M24 {y + 13}H396" stroke="#243346"/>')
    return "".join(body)


def distribution(data):
    ranked = sorted(data["language_bytes"].items(), key=lambda p: (-p[1], p[0]))
    if len(ranked) > 6:
        ranked = ranked[:5] + [("Other", sum(v for _, v in ranked[5:]))]
    total = sum(v for _, v in ranked)
    body = [
        box(420, 266),
        panel_header("Most-used languages", '<path d="m6 4-5 6 5 6m8-12 5 6-5 6m-3-14-3 16"/>'),
        txt(24, 61, "Share of repository language bytes", 12, color=MUTED),
    ]
    if not total:
        return "".join(body) + txt(24, 123, "No language bytes reported.", 15, color=MUTED)
    body.append(
        '<clipPath id="segments"><rect x="24" y="80" width="372" height="11" rx="5.5"/></clipPath>'
    )
    offset = 24
    for i, (name, count) in enumerate(ranked):
        pct = count / total
        width = pct * 372
        color = COLORS.get(name, ALTERNATES[i % len(ALTERNATES)])
        body.append(
            f'<rect x="{offset:.5f}" y="80" width="{width:.5f}" height="11" fill="{color}" clip-path="url(#segments)"/>'
        )
        offset += width
        col, row = i % 2, i // 2
        x, y = 24 + col * 196, 124 + row * 48
        body.append(f'<circle cx="{x + 4}" cy="{y - 4}" r="4" fill="{color}"/>')
        body.append(txt(x + 16, y, name, 14, color="#d6e3f0", weight=500))
        value = "<0.1%" if 0 < pct < 0.001 else f"{pct:.1%}"
        body.append(txt(x + 16, y + 19, value, 13, font=MONO, color=MUTED))
    return "".join(body)


def stats_pair(data, compact=False):
    window = data.get("commit_window", data)
    w, h = (420, 544) if compact else (852, 266)
    x, y = (0, 278) if compact else (432, 0)
    return svg(
        w,
        h,
        "Public GitHub activity and byte-weighted languages",
        f"<desc>GitHub indexed {data['commits']:,} commits by Suleiman in public repositories. "
        f"The count includes author dates from {window['from']} through {window['through']}, inclusive.</desc>\n"
        + activity(data) + f'<g transform="translate({x} {y})">' + distribution(data) + "</g>",
    )


def streak_card(data, compact=False):
    w, h = (420, 166) if compact else (852, 160)
    total, current, longest = streaks(
        data["daily_counts"], last_day_is_open=data.get("as_of_date") == data["through"]
    )
    body = [box(w, h), txt(w / 2, 25, period(data), 13, font=MONO, color=MUTED, anchor="middle")]
    for i, (value, label) in enumerate(
        [(total, "Total contributions"), (current, "Current streak"), (longest, "Longest streak")]
    ):
        cx, cy = w * (i + 0.5) / 3, 83
        if i == 1:
            body.extend(
                [
                    f'<circle cx="{cx}" cy="{cy}" r="35" fill="#102035" stroke="#3f74a7"/>',
                    f'<circle cx="{cx}" cy="{cy}" r="39" fill="none" stroke="#294462" stroke-dasharray="1 7"/>',
                ]
            )
        else:
            edge = w / 3 if i == 0 else 2 * w / 3
            body.append(f'<path d="M{edge} 64v40" stroke="#253549"/>')
        body.append(
            txt(
                cx,
                cy + 8,
                f"{value:,}",
                27 if compact else 31,
                font=MONO,
                weight=600,
                anchor="middle",
                color=ICE if i == 1 else TEXT,
            )
        )
        if i:
            body.append(
                txt(cx, cy + 24, "day" if value == 1 else "days", 10, color=MUTED, anchor="middle")
            )
        body.append(txt(cx, 143, label, 13 if compact else 15, color="#cddaea", anchor="middle"))
    return svg(
        w,
        h,
        f"{period(data)}. {total} contributions. Current streak {current} days. Longest {longest} days.",
        "".join(body),
    )
