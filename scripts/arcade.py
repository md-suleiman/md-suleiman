"""A script-free Pac-Man pass over actual calendar cells, with a folded mobile board."""

from datetime import date, timedelta

from cards import period
from svg import MONO, MOTION_STYLE, box, svg, txt

PITCH = 15
DAY = timedelta(days=1)
DARK = (
    "#0b1523",
    "#293b51",
    "#e3effc",
    "#a9bfd7",
    ["#1b2a3d", "#214976", "#2869a4", "#4497d5", "#83cbff"],
)
LIGHT = (
    "#f4f8fd",
    "#b9cadd",
    "#1d3550",
    "#465e7a",
    ["#e1e8f1", "#c4ddf4", "#9bc6ec", "#62a0d5", "#3276b4"],
)


def chase(points, fallback):
    pending = set(points) or set(fallback)
    pos = min(pending)
    route = [pos]

    def move(target):
        nonlocal pos
        x, y = pos
        while (x, y) != target:
            if x != target[0]:
                x += 1 if x < target[0] else -1
            else:
                y += 1 if y < target[1] else -1
            pos = x, y
            route.append(pos)
            pending.discard(pos)

    pending.discard(pos)
    while pending:
        x, y = pos
        move(min(pending, key=lambda p: (abs(x - p[0]) + abs(y - p[1]), p)))
    if len(route) == 1:
        x, y = pos
        move((x, y + 1 if y < 6 else y - 1))
    move(route[0])
    return route


def coords(cell):
    return cell[0] * PITCH + 7, cell[1] * PITCH + 7


def sprite(route, shape, duration, delay=0, orient=False):
    # Rotate the closed route to start each ghost a few cells behind Pac-Man.
    ring = route[:-1]
    index = (-delay) % len(ring)
    ring = ring[index:] + ring[:index]
    ring.append(ring[0])
    points = [coords(p) for p in ring]
    path = "M" + " L".join(f"{x} {y}" for x, y in points)
    facing = ""
    if orient:
        turns = []
        for i, ((x, y), (nx, ny)) in enumerate(zip(ring, ring[1:])):
            angle = 0 if nx > x else 180 if nx < x else 90 if ny > y else -90
            if not turns or turns[-1][1] != angle:
                turns.append((i / (len(ring) - 1), angle))
        turns.append((1, turns[0][1]))
        facing = (
            f'<animateTransform attributeName="transform" type="rotate" calcMode="discrete" '
            f'values="{";".join(str(a) for _, a in turns)}" keyTimes="{";".join(f"{t:.6f}" for t, _ in turns)}" '
            f'dur="{duration}s" repeatCount="indefinite"/>'
        )
    x, y = points[0]
    static_shape = shape.split("<animate ")[0] + "</path>" if orient else shape
    return (
        f'<g class="motion"><animateMotion path="{path}" dur="{duration}s" repeatCount="indefinite" calcMode="paced"/>'
        f'<g>{facing}{shape}</g></g><g class="still" transform="translate({x} {y})">{static_shape}</g>'
    )


def ghost(color):
    return (
        f'<path d="M-5.5 5V-.6a5.5 5.5 0 0 1 11 0V5l-2.7-1.9L0 5l-2.8-1.9z" fill="{color}" stroke="#263244" stroke-width=".6"/>'
        '<g fill="#fafcff"><ellipse cx="-.9" cy="-1.2" rx="1.55" ry="2.1"/><ellipse cx="2.8" cy="-1.2" rx="1.55" ry="2.1"/></g>'
        '<g fill="#223452"><circle cx="-.35" cy="-1.2" r=".77"/><circle cx="3.35" cy="-1.2" r=".77"/></g>'
    )


def month_labels(first, last, row_start):
    """Label each month visible on this strip, including short edge weeks."""
    labels = []
    d = first
    while d <= last:
        col = (d - row_start).days // 7
        labels.append((24 + col * PITCH + 9, d.strftime("%b")))
        d = (d.replace(day=28) + 4 * DAY).replace(day=1)

    # Only the opening partial month can be less than four columns long.
    # Share the offset across the pair, using the left gutter for tight starts.
    if len(labels) > 1:
        (x, a), (y, b) = labels[:2]
        # With a two-column December, keep Jan over its first week while
        # giving the short opening month a little more breathing room.
        if first.month == 12 and len(labels) > 2 and y - x == 2 * PITCH:
            y += 3
        shift = max(0, 26 - (y - x)) / 2
        labels[:2] = [(x - shift, a), (y + shift, b)]
    return labels


def arcade(data, light=False, compact=False):
    surface, border, ink, sub, colors = LIGHT if light else DARK
    start = date.fromisoformat(data["from"])
    week0 = start - DAY * ((start.weekday() + 1) % 7)
    cells = {}
    for i, count in enumerate(data["daily_counts"]):
        d = start + i * DAY
        cells[((d - week0).days // 7, (d.weekday() + 1) % 7)] = (d, count)
    weeks = max(x for x, y in cells) + 1
    active = [p for p, (_, v) in cells.items() if v > 0]
    route = chase(active, [min(cells), max(cells)])
    duration = round((len(route) - 1) * 0.24, 3)
    arrivals = {}
    for i, p in enumerate(route[:-1]):
        arrivals.setdefault(p, i / (len(route) - 1))
    pitch = PITCH
    board = []
    for point, (d, n) in cells.items():
        x, y = coords(point)
        level = sum(n >= k for k in (1, 2, 4, 8))
        board.append(
            f'<rect x="{x - 6}" y="{y - 6}" width="12" height="12" rx="2.7" fill="{colors[level]}"><title>{d}: {n} contributions</title></rect>'
        )
        if n:
            t = arrivals[point]
            anim = (
                ""
                if t == 0
                else (
                    f'<animate attributeName="opacity" values="1;0;0" keyTimes="0;{t:.6f};1" '
                    f'calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/>'
                )
            )
            dot = f'cx="{x}" cy="{y}" r="1.7" fill="{"#193451" if light else "#e2f1ff"}"'
            board.append(
                f'<circle class="motion" {dot} opacity="{0 if t == 0 else 1}">{anim}</circle>'
                f'<circle class="still" {dot}/>'
            )
    wide = "M0 0L5.1 -3.6A6.25 6.25 0 1 0 5.1 3.6Z"
    shut = "M0 0L6.24 -.3A6.25 6.25 0 1 0 6.24 .3Z"
    pac = (
        f'<path d="{wide}" fill="#ffd45b" stroke="#6d5021" stroke-width=".45"><animate attributeName="d" '
        f'values="{wide};{shut};{wide}" dur=".33s" repeatCount="indefinite"/></path>'
    )
    board.extend(
        [
            sprite(route, ghost("#bd9fe9"), duration, 6),
            sprite(route, ghost("#7bdad5"), duration, 3),
            sprite(route, pac, duration, orient=True),
        ]
    )
    pieces = [(0, weeks)]
    if compact:
        half = (weeks + 1) // 2
        pieces = [(0, half), (half, weeks)]
    w = max(b - a for a, b in pieces) * pitch + 48
    h = 74 + len(pieces) * 136 + 21
    body = [
        MOTION_STYLE,
        box(w, h, 14, surface, border),
        txt(23, 31, "Contribution calendar", 18, color=ink, weight=600),
        txt(23, 52, period(data), 12, color=sub, font=MONO),
        '<defs><g id="board">' + "".join(board) + "</g></defs>",
    ]
    for row, (a, b) in enumerate(pieces):
        top = 82 + row * 136
        row_start = week0 + DAY * (7 * a)
        first = max(start, row_start)
        last = min(date.fromisoformat(data["through"]), week0 + DAY * (7 * b - 1))
        for x, month in month_labels(first, last, row_start):
            body.append(txt(x, top - 4, month, 10, color=sub, font=MONO, anchor="middle"))
        body.append(
            f'<svg x="24" y="{top + 4}" width="{(b - a) * pitch}" height="{7 * pitch}" viewBox="{a * pitch} 0 {(b - a) * pitch} {7 * pitch}" overflow="hidden">'
            '<use xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#board"/></svg>'
        )
    legend = "Daily contributions"
    y = h - 15
    body.append(txt(24, y, legend, 11, color=sub, font=MONO))
    for i, label in enumerate(("0", "1", "2–3", "4–7", "8+")):
        x = w - 207 + i * 38
        body.append(f'<rect x="{x}" y="{y - 8}" width="9" height="9" rx="2" fill="{colors[i]}"/>')
        body.append(txt(x + 12, y, label, 10, color=sub, font=MONO))
    return svg(
        w,
        h,
        "Pac-Man and two ghosts traverse Suleiman’s GitHub contribution calendar. " + period(data),
        "\n".join(body),
    )
