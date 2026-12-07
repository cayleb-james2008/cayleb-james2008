#!/usr/bin/env python3
"""Keeps the contribution lights in assets/banner.svg current: the last 12 weeks of GitHub contributions,
drawn as a grid of lights in the window sky. Reads daily counts with GITHUB_TOKEN; rewrites only the
part of the svg between the <!--c--> markers."""
import json
import os
import pathlib
import re
import urllib.request

LOGIN, WEEKS, X0, Y0, PITCH = "cayleb-james2008", 12, 168, 13, 4
QUERY = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{weeks{"
         "contributionDays{contributionCount weekday}}}}}}")
COLORS = ["#4a4a9a", "#2b7a4b", "#2fa05a", "#3fd068", "#7bf0a0"]


def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-art"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def level(c):
    return 0 if c <= 0 else 1 if c < 3 else 2 if c < 10 else 3 if c < 30 else 4


def rects(levels):
    """levels: {(week, weekday): 0..4}. Level 0 is a dim light so the grid shape stays visible."""
    out = []
    for (i, j), lv in sorted(levels.items()):
        extra = f' class="cs" style="animation-delay:-{(i * 7 + j * 3) % 5}s"' if lv == 4 else ""
        op = ' fill-opacity=".35"' if lv == 0 else ""
        out.append(f'<rect x="{X0 + i * PITCH}" y="{Y0 + j * PITCH}" width="3" height="3" fill="{COLORS[lv]}"{op}{extra}/>')
    return "".join(out)


def main(path="assets/banner.svg"):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    weeks = fetch(token)[-WEEKS:]
    levels = {(i, d["weekday"]): level(d["contributionCount"]) for i, w in enumerate(weeks) for d in w["contributionDays"]}
    p = pathlib.Path(path)
    p.write_text(re.sub(r"<!--c-->.*?<!--/c-->", lambda _: f"<!--c-->{rects(levels)}<!--/c-->", p.read_text(), flags=re.S))


if __name__ == "__main__":
    main()
