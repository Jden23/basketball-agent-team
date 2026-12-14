"""Draw the basketball court as a picture (SVG) for the web page."""

COURT_W, COURT_H = 600, 320

# Where each player stands on its own side. Red attacks the right basket, Blue the left.
SPOTS = {
    "Red": {"PG": (130, 160), "SF": (200, 70), "C": (210, 250)},
    "Blue": {"PG": (470, 160), "SF": (400, 70), "C": (390, 250)},
}
BASKETS = {"Red": (572, 160), "Blue": (28, 160)}
COLORS = {"Red": "#e53935", "Blue": "#1e88e5"}


def _ball_position(team: str, holder: str, action: str, result: str) -> tuple[float, float]:
    """Where the ball ends up after this turn."""
    if action == "shoot":
        return BASKETS[team]
    if action.startswith("pass:") and "passed to" in result:
        return SPOTS[team][action.split(":", 1)[1]]
    return SPOTS[team][holder]


def court_svg(team: str, holder: str, action: str, result: str) -> str:
    """Build the court picture for one turn."""
    ball_x, ball_y = _ball_position(team, holder, action, result)
    holder_x, holder_y = SPOTS[team][holder]
    parts = [
        f'<svg viewBox="0 0 {COURT_W} {COURT_H}" xmlns="http://www.w3.org/2000/svg" '
        'style="width:100%;max-width:700px;border-radius:12px;background:#d98c3f">',
        # court lines
        f'<rect x="6" y="6" width="{COURT_W-12}" height="{COURT_H-12}" fill="none" stroke="white" stroke-width="3"/>',
        f'<line x1="{COURT_W/2}" y1="6" x2="{COURT_W/2}" y2="{COURT_H-6}" stroke="white" stroke-width="3"/>',
        f'<circle cx="{COURT_W/2}" cy="{COURT_H/2}" r="45" fill="none" stroke="white" stroke-width="3"/>',
        '<rect x="6" y="105" width="95" height="110" fill="none" stroke="white" stroke-width="3"/>',
        f'<rect x="{COURT_W-101}" y="105" width="95" height="110" fill="none" stroke="white" stroke-width="3"/>',
        # hoops
        f'<circle cx="{BASKETS["Blue"][0]}" cy="{BASKETS["Blue"][1]}" r="9" fill="none" stroke="#ff7043" stroke-width="3"/>',
        f'<circle cx="{BASKETS["Red"][0]}" cy="{BASKETS["Red"][1]}" r="9" fill="none" stroke="#ff7043" stroke-width="3"/>',
    ]

    # action arrow from the holder
    if action.startswith("pass:"):
        tx, ty = SPOTS[team][action.split(":", 1)[1]]
        parts.append(f'<line x1="{holder_x}" y1="{holder_y}" x2="{tx}" y2="{ty}" stroke="yellow" stroke-width="3" stroke-dasharray="8 6"/>')
    elif action == "shoot":
        bx, by = BASKETS[team]
        parts.append(f'<line x1="{holder_x}" y1="{holder_y}" x2="{bx}" y2="{by}" stroke="yellow" stroke-width="3" stroke-dasharray="8 6"/>')

    # all players of both teams
    for t in ("Red", "Blue"):
        for pos, (x, y) in SPOTS[t].items():
            ring = ' stroke="yellow" stroke-width="5"' if (t == team and pos == holder) else ' stroke="white" stroke-width="2"'
            parts.append(f'<circle cx="{x}" cy="{y}" r="20" fill="{COLORS[t]}"{ring}/>')
            parts.append(f'<text x="{x}" y="{y+5}" text-anchor="middle" font-size="13" font-weight="bold" fill="white">{pos}</text>')

    # ball
    parts.append(f'<circle cx="{ball_x}" cy="{ball_y - 26}" r="8" fill="#ffb300" stroke="black" stroke-width="1.5"/>')

    # points flash
    if "scored" in result:
        parts.append(f'<text x="{COURT_W/2}" y="48" text-anchor="middle" font-size="34" font-weight="bold" fill="#fff59d" stroke="black" stroke-width="1">+2 POINTS!</text>')
    elif "missed" in result:
        parts.append(f'<text x="{COURT_W/2}" y="48" text-anchor="middle" font-size="26" font-weight="bold" fill="white">MISSED</text>')
    elif "Turnover" in result:
        parts.append(f'<text x="{COURT_W/2}" y="48" text-anchor="middle" font-size="26" font-weight="bold" fill="white">TURNOVER</text>')

    parts.append("</svg>")
    return "".join(parts)
