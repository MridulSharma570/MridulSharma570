#!/usr/bin/env python3
"""Generate assets/stats.svg — a self-contained stats card.

Draws total stars (non-excluded public repos), repo count, followers and
a language breakdown (by bytes) across public repos. Runs in CI with the
built-in GITHUB_TOKEN; needs no external service.

The output is byte-stable when the numbers do not change, so CI does not
create spurious commits.
"""
import html
import json
import os
import sys
import urllib.request

OWNER = "MridulSharma570"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "stats.svg")

# Kept in sync with update_readme.py — client work, gifts, stubs, duplicates.
EXCLUDE = [
    "fighter-jets", "happy-birthday", "kirana-store", "simar-",
    "mof_1", "mof_2", "personal-community",
    "aegisos", "edith", "velora", "polisward",
    "website.", "ventrik", "cvoria", "bob-ai-agent", "aurora",
    "game", "resume-forge-ai", "forge-field",
    "mridulsharma570",  # the profile repository itself
]

LANG_COLORS = {
    "TypeScript": "#3178C6",
    "JavaScript": "#F7DF1E",
    "Python": "#3572A5",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "C++": "#F34B7D",
    "C": "#A8B9CC",
    "Shell": "#89E051",
    "Go": "#00ADD8",
    "Java": "#B07219",
    "Rust": "#DEA584",
    "Vue": "#41B883",
}
DEFAULT_COLOR = "#8B94B8"

TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def api(path: str):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-stats-generator",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch():
    user = api(f"/users/{OWNER}")
    repos = api(f"/users/{OWNER}/repos?per_page=100&type=owner&sort=pushed&direction=desc")
    included = []
    for r in repos:
        low = r["name"].lower()
        if r.get("fork") or r.get("archived") or r.get("private"):
            continue
        if any(x in low for x in EXCLUDE):
            continue
        included.append(r)

    total_stars = sum(r.get("stargazers_count", 0) for r in included)

    lang_bytes: dict[str, int] = {}
    for r in included:
        try:
            langs = api(f"/repos/{OWNER}/{r['name']}/languages")
        except Exception:
            langs = {}
        for lang, count in langs.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + count

    follows = user.get("followers", 0)
    return total_stars, len(included), follows, lang_bytes


def language_bar(lang_bytes: dict[str, int], x: int, y: int, width: int, height: int) -> tuple[str, str]:
    total = sum(lang_bytes.values())
    if total == 0:
        return ("", '<text x="%d" y="%d" fill="#8B94B8" font-size="12">No public language data yet</text>' % (x, y + 12))
    parts = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top, rest = parts[:4], parts[4:]
    if rest:
        top = top + [("Other", sum(v for _, v in rest))]

    bar = [f'<clipPath id="barclip"><rect x="{x}" y="{y}" width="{width}" height="{height}" rx="6"/></clipPath>']
    bar.append(f'<g clip-path="url(#barclip)">')
    cx = x
    for lang, count in top:
        seg = max(1, round(width * count / total))
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        bar.append(f'<rect x="{cx}" y="{y}" width="{seg}" height="{height}" fill="{color}"/>')
        cx += seg
    bar.append('</g>')

    # legend: up to 5 chips, two rows of 3
    legend_y = y + height + 24
    legend = []
    for i, (lang, count) in enumerate(top):
        col = i % 3
        row = i // 3
        lx = x + col * 200
        ly = legend_y + row * 26
        pct = count / total * 100
        pct_text = f"{pct:.0f}" if pct >= 10 else f"{pct:.1f}"
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        legend.append(
            f'<circle cx="{lx}" cy="{ly - 4}" r="5" fill="{color}"/>'
            f'<text x="{lx + 11}" y="{ly}" fill="#C9D4EC" font-size="12.5">{html.escape(lang)} · {pct_text}%</text>'
        )
    return "\n".join(bar), "\n".join(legend)


def build_svg() -> str:
    stars, repos, followers, lang_bytes = fetch()
    W, H = 660, 250

    stat_cells = [
        ("TOTAL STARS", str(stars)),
        ("FEATURED REPOS", str(repos)),
        ("FOLLOWERS", str(followers)),
    ]
    cells = []
    cell_w = (W - 56) // 3
    for i, (label, value) in enumerate(stat_cells):
        cx = 28 + i * cell_w
        cells.append(
            f'<text x="{cx}" y="84" fill="#D4AF37" font-size="11" letter-spacing="2.4">{label}</text>'
            f'<text x="{cx}" y="126" fill="#E8ECF8" font-size="34" font-weight="700">{value}</text>'
        )
        if i:
            cells.append(f'<line x1="{cx - 26}" y1="58" x2="{cx - 26}" y2="130" stroke="#1F2A44" stroke-width="1.5"/>')

    bar_svg, legend_svg = language_bar(lang_bytes, 28, 158, W - 56, 12)

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub stats for {html.escape(OWNER)}">
  <rect width="{W}" height="{H}" rx="14" fill="#0D1420" stroke="#1F2A44" stroke-width="1.5"/>
  <rect x="28" y="26" width="34" height="3" rx="1.5" fill="#D4AF37"/>
  <text x="28" y="48" fill="#E8ECF8" font-size="16" font-weight="600" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">Mridul Sharma · GitHub</text>
  <g font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">
    {''.join(cells)}
    {bar_svg}
    {legend_svg}
  </g>
</svg>
"""


def main() -> int:
    svg = build_svg()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    try:
        with open(OUT, encoding="utf-8") as f:
            if f.read() == svg:
                print("stats.svg already up to date — no changes")
                return 0
    except FileNotFoundError:
        pass
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print("stats.svg written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
