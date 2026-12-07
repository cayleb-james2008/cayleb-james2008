#!/usr/bin/env python3
"""Keeps the contribution lights in assets/banner.svg current: the last 12 weeks of GitHub contributions,
drawn as a small panel in the window. Reads daily counts with GITHUB_TOKEN; rewrites only the
part of the svg between the <!--c--> markers."""
import json
import os
import pathlib
import re
import urllib.request

LOGIN, WEEKS, X0, Y0, PITCH, CELL = "cayleb-james2008", 12, 172.4, 17.6, 3.55, 2.8
QUERY = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{weeks{"
         "contributionDays{contributionCount weekday}}}}}}")
COLORS = ["#1c2430", "#0e4429", "#006d32", "#26a641", "#39d353"]  # GitHub dark greens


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
    """levels: {(week, weekday): 0..4}. Still squares, one per day."""
    return "".join(f'<rect x="{X0 + i * PITCH:g}" y="{Y0 + j * PITCH:g}" width="{CELL}" height="{CELL}" rx=".5" fill="{COLORS[lv]}"/>'
                   for (i, j), lv in sorted(levels.items()))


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
