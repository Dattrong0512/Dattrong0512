"""Draw assets/activity-{light,dark}.svg from a public GitHub contribution calendar.

Usage: python scripts/activity.py <github-username>
"""
import re
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

THEMES = {
    "light": dict(bg="#ffffff", line="#d0d7de", grid="#eaeef2", ink="#1f2328", muted="#59636e", accent="#2370cd"),
    "dark": dict(bg="#0d1117", line="#30363d", grid="#21262d", ink="#f0f6fc", muted="#8b949e", accent="#519ced"),
}
LEFT, RIGHT, TOP, BASE = 84, 952, 176, 356  # plot area


def fetch(user):
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                 headers={"User-Agent": "profile-activity-chart"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    dates = {}
    for tag in re.findall(r"<td[^>]*data-date[^>]*>", html):
        dates[re.search(r' id="([^"]+)"', tag)[1]] = date.fromisoformat(re.search(r'data-date="([^"]+)"', tag)[1])
    days = {}
    for cell, text in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)', html):
        if cell in dates:
            n = re.match(r"[\d,]+", text)
            days[dates[cell]] = int(n[0].replace(",", "")) if n else 0
    if len(days) < 350:
        sys.exit(f"Only parsed {len(days)} days; GitHub's page format may have changed. Images left as they were.")
    return dict(sorted(days.items()))


def streaks(days):
    longest = run = 0
    for n in days.values():
        run = run + 1 if n else 0
        longest = max(longest, run)
    last = max(days)
    if not days[last]:  # today may simply not have started yet
        last -= timedelta(days=1)
    current = 0
    while days.get(last):
        current += 1
        last -= timedelta(days=1)
    return current, longest


def curve(pts):
    """Smooth path through evenly spaced points that never overshoots them (monotone cubic)."""
    step = pts[1][0] - pts[0][0]
    rise = [q[1] - p[1] for p, q in zip(pts, pts[1:])]
    slope = [0.0] + [2 * a * b / (a + b) if a * b > 0 else 0.0 for a, b in zip(rise, rise[1:])] + [0.0]
    path = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for (x, y), (x2, y2), m, m2 in zip(pts, pts[1:], slope, slope[1:]):
        path += f"C{x + step / 3:.1f} {y + m / 3:.1f} {x2 - step / 3:.1f} {y2 - m2 / 3:.1f} {x2:.1f} {y2:.1f}"
    return path


def draw(days, t):
    # Seven-day bins counted back from today, so the last point is always a full week.
    dates, counts = list(days), list(days.values())
    skip = len(dates) % 7
    weeks = [(dates[i], sum(counts[i:i + 7])) for i in range(skip, len(dates), 7)]
    peak = max(n for _, n in weeks) or 1
    step = (RIGHT - LEFT) / (len(weeks) - 1)

    def height(n):
        return BASE - (BASE - TOP) * (n / peak) ** 0.5

    pts = [(LEFT + i * step, height(n)) for i, (_, n) in enumerate(weeks)]
    line = curve(pts)

    grid = ""
    ticks = [v for v in (0, 10, 50, 100, 200, 500, 1000, 2000, 5000) if v <= peak]
    shown = []
    for v in ticks:
        if not shown or height(shown[-1]) - height(v) >= 26:
            shown.append(v)
    for v in shown:
        y = height(v)
        grid += (f'<path d="M{LEFT} {y:.1f}H{RIGHT}" stroke="{t["line"] if v == 0 else t["grid"]}"/>'
                 f'<text x="{LEFT - 12}" y="{y + 4.5:.1f}" text-anchor="end" font-size="13" fill="{t["muted"]}">{v:,}</text>')
    months = ""
    for i, (day, _) in enumerate(weeks):
        firsts = [day + timedelta(days=k) for k in range(7) if (day + timedelta(days=k)).day == 1]
        if firsts:
            months += f'<text x="{pts[i][0]:.0f}" y="{BASE + 24}" text-anchor="middle" font-size="13" fill="{t["muted"]}">{firsts[0]:%b}</text>'

    top = max(range(len(weeks)), key=lambda i: weeks[i][1])
    px, py = pts[top]
    side, dx = ("end", -14) if px > (LEFT + RIGHT) / 2 else ("start", 14)
    best = weeks[top]
    mark = (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{t["accent"]}" stroke="{t["bg"]}" stroke-width="2"/>'
            f'<text x="{px + dx:.1f}" y="{py + 5:.1f}" text-anchor="{side}" font-size="14" fill="{t["ink"]}" stroke="{t["bg"]}" stroke-width="6" paint-order="stroke">'
            f'Best week: {best[1]:,} from {best[0].day} {best[0]:%b}</text>')

    current, longest = streaks(days)
    total, active = sum(counts), sum(n > 0 for n in counts)
    stats = ""
    for i, (value, label) in enumerate([(total, "contributions this past year"), (active, "active days"),
                                        (longest, "days, longest streak"), (current, "days, current streak")]):
        x = 125 + i * 250
        stats += (f'<text x="{x}" y="72" text-anchor="middle" font-size="36" font-weight="700" fill="{t["ink"]}">{value:,}</text>'
                  f'<text x="{x}" y="98" text-anchor="middle" font-size="14" fill="{t["muted"]}">{label}</text>')
        if i:
            stats += f'<path d="M{i * 250} 42V100" stroke="{t["line"]}"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 430" width="1000" height="430" role="img" aria-labelledby="t d">
<title id="t">GitHub contributions per week in the last year</title>
<desc id="d">{total:,} contributions on {active} active days. Longest streak {longest} days, current streak {current} days. Best week had {best[1]:,}, starting {best[0]:%d %B %Y}.</desc>
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["accent"]}" stop-opacity=".38"/><stop offset="1" stop-color="{t["accent"]}" stop-opacity=".04"/></linearGradient></defs>
<style>
text {{ font-family: "Segoe UI", -apple-system, "Helvetica Neue", Arial, sans-serif; }}
.l {{ stroke-dasharray: 1; animation: d 1.4s ease-out backwards; }}
.a {{ animation: f .8s ease-out .6s backwards; }}
@keyframes d {{ from {{ stroke-dashoffset: 1; }} }}
@keyframes f {{ from {{ opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{ .l, .a {{ animation: none; }} }}
</style>
<rect x="1" y="1" width="998" height="428" rx="14" fill="{t["bg"]}" stroke="{t["line"]}"/>
{stats}
<text x="48" y="146" font-size="14" fill="{t["muted"]}">Contributions per week (square-root scale)</text>
{grid}
{months}
<path class="a" d="{line}L{RIGHT} {BASE}L{LEFT} {BASE}Z" fill="url(#g)"/>
<path class="l" pathLength="1" d="{line}" fill="none" stroke="{t["accent"]}" stroke-width="2.5" stroke-linejoin="round"/>
{mark}
</svg>
'''


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = fetch(sys.argv[1])
    out = Path(__file__).resolve().parent.parent / "assets"
    for name, theme in THEMES.items():
        (out / f"activity-{name}.svg").write_text(draw(data, theme), encoding="utf-8", newline="\n")
    print(f"{sum(data.values())} contributions over {len(data)} days")
