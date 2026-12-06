#!/usr/bin/env python3
"""Writes assets/banner.svg: an animated pixel-block banner of the last 12 weeks of GitHub contributions.

Image only (no text, no scripts). Reads daily counts from the GitHub GraphQL API with GITHUB_TOKEN,
or from a JSON file with --snapshot (same shape as GraphQL's contributionCalendar.weeks)."""
import argparse
import json
import math
import os
import pathlib
import urllib.request

W, H, WEEKS = 830, 300, 12
YAW, PITCH, KY, UNIT = math.radians(18), math.radians(32), 1.15, 7
QUERY = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{weeks{"
         "contributionDays{date contributionCount weekday}}}}}}")


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-banner"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def cells_from(weeks):
    weeks = weeks[-WEEKS:]
    return len(weeks), {(i, d["weekday"]): d["contributionCount"] for i, w in enumerate(weeks) for d in w["contributionDays"]}


def hx(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, t):
    ra, rb = [[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b)]
    return hx([x + (y - x) * t for x, y in zip(ra, rb)])


def n(v):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def level(c):
    return 0 if c <= 0 else 1 if c < 3 else 2 if c < 10 else 3 if c < 30 else 4


def render(nw, cells):
    cy, sy, sp = math.cos(YAW), math.sin(YAW), math.sin(PITCH)
    proj = lambda X, Y: (X * cy - Y * KY * sy, (X * sy + Y * KY * cy) * sp)  # noqa: E731
    pad, bottom, slab, gap = 18, 30, 0.45, 0.10
    corners = [proj(X, Y) for X in (-slab, nw + slab) for Y in (-slab, 7 + slab)]
    xlo, xhi = min(p[0] for p in corners), max(p[0] for p in corners)
    u = (W - 2 * pad) / (xhi - xlo)
    ox, oy = pad - xlo * u, (H - bottom) - max(p[1] * u for p in corners)
    P = lambda X, Y: (ox + proj(X, Y)[0] * u, oy + proj(X, Y)[1] * u)  # noqa: E731
    w = 1 - 2 * gap
    e1 = (w * cy * u, w * sy * sp * u)
    e2 = (w * KY * sy * u, -w * KY * cy * sp * u)
    greens = {1: "#5fb04a", 2: "#4a9a3b", 3: "#3a7f31", 4: "#2d6a2a"}
    active = [i for (i, j), c in cells.items() if c > 0]
    i0, i1 = (min(active), max(active)) if active else (0, 1)
    pts = [P(-slab, -slab), P(nw + slab, -slab), P(nw + slab, 7 + slab), P(-slab, 7 + slab)]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-label="Animated pixel-block chart of recent GitHub contributions">'
           f'<style>@keyframes up{{from{{transform-origin:center bottom;opacity:0}}}}</style>'
           f'<rect width="{W}" height="{H}" rx="14" fill="#7ec8f0"/>']
    for k in range(3):
        out.append(f'<g opacity=".9"><animateTransform attributeName="transform" type="translate" from="-120 0" to="{W + 40} 0" '
                   f'dur="{48 + k * 9}s" begin="-{k * 17}s" repeatCount="indefinite"/>'
                   f'<rect x="0" y="{16 + k * 26}" width="64" height="12" fill="#ffffff"/>'
                   f'<rect x="12" y="{8 + k * 26}" width="34" height="8" fill="#ffffff"/></g>')
    out.append(f'<path d="M{" L".join(f"{n(x)} {n(y)}" for x, y in pts)}Z" fill="#5a3d1c"/>')
    for i in range(nw):
        for j in range(7):
            c = cells.get((i, j), 0)
            lv = level(c)
            if not lv:
                continue
            h = UNIT * lv
            fr = mix("#8b5a2b", "#000000", .1 * (4 - lv))
            sd = mix("#6d4421", "#000000", .1)
            D = P(i + gap, j + 1 - gap)
            delay = (i - i0) / max(i1 - i0, 1) * 2.4 + j * 0.03
            out.append(
                f'<g transform="translate({n(D[0])} {n(D[1])})" style="animation:up .8s cubic-bezier(.2,.8,.2,1) {n(delay)}s backwards">'
                f'<path fill="{fr}" d="M0 0L{n(e1[0])} {n(e1[1])}v{n(-h)}L0 {n(-h)}Z"/>'
                f'<path fill="{sd}" d="M{n(e1[0])} {n(e1[1])}L{n(e1[0] + e2[0])} {n(e1[1] + e2[1])}v{n(-h)}L{n(e1[0])} {n(e1[1] - h)}Z"/>'
                f'<path fill="{greens[lv]}" d="M0 {n(-h)}L{n(e1[0])} {n(e1[1] - h)}L{n(e1[0] + e2[0])} {n(e1[1] + e2[1] - h)}L{n(e2[0])} {n(e2[1] - h)}Z"/></g>')
    out.append("</svg>\n")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", default="cayleb-james2008")
    ap.add_argument("--snapshot", help="JSON file of contributionCalendar weeks instead of the API")
    ap.add_argument("--out", default="assets/banner.svg")
    a = ap.parse_args()
    if a.snapshot:
        weeks = json.loads(pathlib.Path(a.snapshot).read_text())
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        weeks = fetch(a.login, token)
    nw, cells = cells_from(weeks)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(nw, cells), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes, {nw} weeks, {sum(cells.values())} contributions)")


if __name__ == "__main__":
    main()
