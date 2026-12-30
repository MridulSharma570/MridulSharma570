#!/usr/bin/env python3
"""Regenerate the dynamic regions of README.md from the GitHub API.

Updates exactly two delimited blocks in-place:
  <!-- auto:recent:start --> ... <!-- auto:recent:end -->
  <!-- auto:meta:start --> ... <!-- auto:meta:end -->

Source code stays private: the table intentionally publishes only repo
names, language, last-push date and a live-URL when one exists — never
links into the repositories themselves.

The file is only modified when the table actually changed.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

OWNER = "MridulSharma570"
HERE = os.path.dirname(os.path.abspath(__file__))
README = os.path.join(HERE, "..", "README.md")

# Repositories intentionally kept off the public list (client work, gifts,
# stubs, duplicates, archives). Matched case-insensitively against the name.
EXCLUDE = [
    "fighter-jets", "happy-birthday", "kirana-store", "simar-",
    "mof_1", "mof_2", "personal-community",
    "aegisos", "edith", "velora", "polisward",
    "website.", "ventrik", "cvoria", "bob-ai-agent", "aurora",
    "game", "resume-forge-ai", "forge-field",
    "mridulsharma570",  # the profile repository itself
]
KEEP = 6

TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def api(path: str):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-readme-automation",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def recent_table() -> str:
    repos = api(f"/users/{OWNER}/repos?per_page=100&sort=pushed&direction=desc&type=owner")
    rows = []
    for r in repos:
        name = r["name"]
        low = name.lower()
        if r.get("fork") or r.get("archived") or r.get("private"):
            continue
        if any(x in low for x in EXCLUDE):
            continue
        desc = (r.get("description") or "").strip().replace("|", "\\|").replace("\n", " ")
        if not desc:
            desc = r.get("language") or "—"
        if len(desc) > 96:
            desc = desc[:93].rstrip() + "..."
        pushed = (r.get("pushed_at") or "")[:10]
        home = (r.get("homepage") or "").strip()
        live = f"[↗]({home})" if home.startswith("http") else "—"
        rows.append(f"| {name} | {desc} | {pushed} | {live} |")
        if len(rows) >= KEEP:
            break
    if not rows:
        rows.append("| — | — | — | — |")
    return (
        "| Repository | What | Updated | Live |\n"
        "|:-----------|:-----|:-------:|:----:|\n"
        + "\n".join(rows)
        + "\n"
    )


def main() -> int:
    text = open(README, encoding="utf-8").read()
    table = recent_table()
    recent_block = f"<!-- auto:recent:start -->\n{table}<!-- auto:recent:end -->"
    new_text, n_recent = re.subn(
        r"<!-- auto:recent:start -->.*?<!-- auto:recent:end -->",
        recent_block,
        text,
        flags=re.S,
    )
    if n_recent != 1:
        print("error: could not locate the auto:recent block markers", file=sys.stderr)
        return 1

    if new_text != text:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        meta_block = (
            f"<!-- auto:meta:start -->\n"
            f"_Profile auto-updated {stamp} · generated from the GitHub API._\n"
            f"<!-- auto:meta:end -->"
        )
        new_text, n_meta = re.subn(
            r"<!-- auto:meta:start -->.*?<!-- auto:meta:end -->",
            meta_block,
            new_text,
            flags=re.S,
        )
        if n_meta != 1:
            print("error: could not locate the auto:meta block markers", file=sys.stderr)
            return 1
        open(README, "w", encoding="utf-8").write(new_text)
        print("README.md updated from GitHub data")
    else:
        print("README.md already up to date — no changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
