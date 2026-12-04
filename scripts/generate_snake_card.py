#!/usr/bin/env python3
"""Generate a gitskins-style 'Snake Trail' live status card as an animated SVG.

Fetches the account's contribution calendar from the GitHub GraphQL API and
renders a dark-blue card with:
  * a glowing blue/purple border
  * a header with the live contribution count and a pulsing LIVE badge
  * the contribution graph as blue rounded boxes
  * a skull sprite that runs through every box on a loop (pure SVG animation)

Usage: python3 scripts/generate_snake_card.py <output.svg>
Auth: GITHUB_TOKEN / GH_TOKEN env var, or falls back to `gh auth token`.
"""

import json
import os
import subprocess
import sys
import urllib.request

GRAPHQL = """
query ($name: String!) {
  user(login: $name) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

# Blue palette matching the reference card (empty -> most contributions)
LEVELS = ["#182742", "#1e4976", "#2563eb", "#38bdf8", "#7cc4fa"]

BOX = 13          # box size in px
GAP = 5           # gap between boxes
STEP = BOX + GAP
PAD = 26          # outer padding
GRID_TOP = 96     # y where the grid starts
CARD_H = 252


def get_token():
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    try:
        return subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        raise SystemExit("No GitHub token found (set GITHUB_TOKEN or use gh auth login)")


def get_owner():
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        return repo.split("/")[0]
    return "Anshurawat-tech"


def fetch_calendar(token, owner):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(
            {"query": GRAPHQL, "variables": {"name": owner}}
        ).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req) as resp:
        payload = json.load(resp)
    if "errors" in payload:
        raise SystemExit(f"GraphQL errors: {payload['errors']}")
    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], cal["weeks"]


def level_index(count):
    if count <= 0:
        return 0
    if count < 3:
        return 1
    if count < 6:
        return 2
    if count < 10:
        return 3
    return 4


def build_svg(total, weeks):
    cols = len(weeks)
    grid_w = cols * STEP - GAP
    width = grid_w + PAD * 2

    boxes = []
    centers = []
    for c, week in enumerate(weeks):
        x = PAD + c * STEP
        for r, day in enumerate(week["contributionDays"][:7]):
            y = GRID_TOP + r * STEP
            color = LEVELS[level_index(day["contributionCount"])]
            boxes.append(
                f'<rect x="{x}" y="{y}" width="{BOX}" height="{BOX}" rx="3" fill="{color}"/>'
            )
            centers.append((x + BOX / 2, y + BOX / 2))

    # Trail path: skull runs through the centre of every box, in order
    d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in centers)
    duration = max(30, len(centers) * 0.12)

    skull = (
        '<g>'
        '<rect x="-7" y="-8" width="14" height="16" rx="4" fill="#f1f5f9"/>'
        '<circle cx="-3" cy="-1" r="1.9" fill="#0f172a"/>'
        '<circle cx="3" cy="-1" r="1.9" fill="#0f172a"/>'
        '<animateMotion dur="{dur:.1f}s" repeatCount="indefinite" rotate="0">'
        '<mpath xlink:href="#trail" href="#trail"/>'
        "</animateMotion>"
        "</g>"
    ).replace("{dur:.1f}", f"{duration:.1f}")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {width} {CARD_H}" width="{width}" height="{CARD_H}" font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">
  <defs>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#38bdf8"/>
      <stop offset="0.55" stop-color="#2563eb"/>
      <stop offset="1" stop-color="#8b5cf6"/>
    </linearGradient>
    <filter id="glow" x="-20%" y="-40%" width="140%" height="180%">
      <feGaussianBlur stdDeviation="6" result="b"/>
      <feMerge><feMergeNode in="b"/></feMerge>
    </filter>
  </defs>

  <!-- glowing card -->
  <rect x="6" y="6" width="{width - 12}" height="{CARD_H - 12}" rx="18" fill="#0d1424" stroke="url(#edge)" stroke-width="2" filter="url(#glow)"/>
  <rect x="6" y="6" width="{width - 12}" height="{CARD_H - 12}" rx="18" fill="none" stroke="url(#edge)" stroke-width="1.5"/>

  <!-- header -->
  <text x="{PAD}" y="42" fill="#38bdf8" font-size="13" font-weight="700" letter-spacing="4">SNAKE TRAIL</text>
  <text x="{PAD}" y="70" fill="#e2e8f0" font-size="21" font-weight="700">{total:,} contributions, one continuous run</text>

  <!-- LIVE badge -->
  <g>
    <circle cx="{width - PAD - 40}" cy="52" r="3.5" fill="#4ade80">
      <animate attributeName="opacity" values="1;0.15;1" dur="1.6s" repeatCount="indefinite"/>
    </circle>
    <text x="{width - PAD - 30}" y="57" fill="#f8fafc" font-size="12" font-weight="700" letter-spacing="2">LIVE</text>
  </g>

  <!-- contribution boxes -->
  <g>{"".join(boxes)}</g>

  <!-- faint trail route + skull runner -->
  <path id="trail" d="{d}" fill="none" stroke="#38bdf8" stroke-width="2" opacity="0.14"/>
  {skull}

  <text x="{width - PAD}" y="{CARD_H - 14}" fill="#475569" font-size="10" text-anchor="end">live status · regenerated daily by GitHub Actions</text>
</svg>
"""


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dist/snake-trail-card.svg"
    token = get_token()
    owner = get_owner()
    total, weeks = fetch_calendar(token, owner)
    svg = build_svg(total, weeks)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as fh:
        fh.write(svg)
    print(f"wrote {out} ({len(weeks)} weeks x 7 days, {total:,} contributions)")


if __name__ == "__main__":
    main()