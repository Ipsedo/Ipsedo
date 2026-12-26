"""Generate the "Top Languages" SVG cards (light and dark) in assets/.

Languages are ranked by number of public, non-fork repos using them as primary
language. The percentage is their share of the code size (bytes) over all these
repos. Needs a GitHub token in GITHUB_TOKEN.
"""

import json
import math
import os
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "Ipsedo"
EXCLUDED = {"Jupyter Notebook"}
EXCLUDED_REPOS = {USER}  # the profile repo only holds this script
TOP = 5
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Same colors as the github / github_dark themes of github-profile-summary-cards
THEMES = {
    "light": {"bg": "#ffffff", "border": "#e4e2e2", "title": "#0366d6", "text": "#586069"},
    "dark": {"bg": "#0d1117", "border": "#2e343b", "title": "#0366d6", "text": "#77909c"},
}

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        primaryLanguage { name }
        languages(first: 100) { edges { size node { name color } } }
      }
    }
  }
}
"""


def fetch_repos(token):
    repos, cursor = [], None
    while True:
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": QUERY, "variables": {"login": USER, "cursor": cursor}}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.load(response)
        if result.get("errors"):
            raise RuntimeError(result["errors"])
        page = result["data"]["user"]["repositories"]
        repos += [repo for repo in page["nodes"] if repo["name"] not in EXCLUDED_REPOS]
        if not page["pageInfo"]["hasNextPage"]:
            return repos
        cursor = page["pageInfo"]["endCursor"]


def top_languages(repos):
    """Return [(name, color, repo count, code percentage)], most used first."""
    counts, sizes, colors = Counter(), Counter(), {}
    for repo in repos:
        primary = repo["primaryLanguage"]
        if primary and primary["name"] not in EXCLUDED:
            counts[primary["name"]] += 1
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in EXCLUDED:
                sizes[name] += edge["size"]
                colors[name] = edge["node"]["color"] or "#586e75"
    if not counts:
        raise RuntimeError("no language found")
    total = sum(sizes.values())
    ranked = sorted(counts, key=lambda name: (-counts[name], -sizes[name], name))
    return [(name, colors[name], counts[name], 100 * sizes[name] / total) for name in ranked[:TOP]]


def render(languages, theme):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="340" height="200" viewBox="0 0 340 200" role="img">',
        "<title>Top languages: number of repos and share of code</title>",
        "<style>* { font-family: 'Segoe UI', Ubuntu, \"Helvetica Neue\", Sans-Serif }"
        f" .row {{ font-size: 14px; fill: {theme['text']} }} .num {{ font-size: 13px; text-anchor: end }}</style>",
        f'<rect x="1" y="1" rx="5" ry="5" width="338" height="198" stroke="{theme["border"]}" fill="{theme["bg"]}"/>',
        f'<text x="30" y="40" style="font-size: 22px; fill: {theme["title"]}">Top Languages</text>',
    ]
    for i, (name, color, count, share) in enumerate(languages):
        y = 74 + 25.2 * i
        out += [
            f'<rect x="30" y="{y - 12:.1f}" width="14" height="14" fill="{color}"/>',
            f'<text class="row" x="50" y="{y:.1f}">{escape(name)}</text>',
            f'<text class="row num" x="178" y="{y:.1f}">{count} repo{"s" if count > 1 else ""}</text>',
            f'<text class="row num" x="226" y="{y:.1f}">{share:.1f}%</text>',
        ]

    # Donut: one dashed circle per language, sized by number of repos
    radius, width = 28, 18
    length = 2 * math.pi * radius
    total = sum(language[2] for language in languages)
    gap = 1.5 if len(languages) > 1 else 0
    start = 0.0
    out.append('<g transform="translate(280,117) rotate(-90)" fill="none">')
    for _, color, count, _ in languages:
        arc = length * count / total
        out.append(
            f'<circle r="{radius}" stroke="{color}" stroke-width="{width}"'
            f' stroke-dasharray="{arc - gap:.2f} {length - arc + gap:.2f}" stroke-dashoffset="{-start:.2f}"/>'
        )
        start += arc
    out += ["</g>", "</svg>"]
    return "\n".join(out) + "\n"


def main():
    languages = top_languages(fetch_repos(os.environ["GITHUB_TOKEN"]))
    ASSETS.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (ASSETS / f"languages-{name}.svg").write_text(render(languages, theme), encoding="utf-8")
    for name, _, count, share in languages:
        print(f"{name}: {count} repos, {share:.1f}%")


if __name__ == "__main__":
    main()
