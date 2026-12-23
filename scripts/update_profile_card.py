"""Update the public GitHub statistics in the knight profile card."""
import json
import os
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

CARD = Path("assets/knight-terminal.svg")
START = "<!-- PROFILE_STATS_START -->"
END = "<!-- PROFILE_STATS_END -->"


def request_json(url, token, payload=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "knight-profile-card",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def get_stats(login, token):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", login):
        raise ValueError("Invalid GitHub username")
    user = request_json(f"https://api.github.com/users/{login}", token)
    stars = 0
    page = 1
    while True:
        repos = request_json(
            f"https://api.github.com/users/{login}/repos?type=owner&per_page=100&page={page}",
            token,
        )
        stars += sum(int(repo["stargazers_count"]) for repo in repos)
        if len(repos) < 100:
            break
        page += 1
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection { contributionCalendar { totalContributions } }
      }
    }
    """
    result = request_json(
        "https://api.github.com/graphql", token,
        {"query": query, "variables": {"login": login}},
    )
    if result.get("errors") or not result.get("data", {}).get("user"):
        raise RuntimeError("GitHub GraphQL did not return contribution data")
    contributions = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return [
        ("Public repos", int(user["public_repos"])),
        ("Public stars", stars),
        ("Followers", int(user["followers"])),
        ("Contributions / year", int(contributions)),
    ]


def render_stats(items):
    lines = [START]
    for i, (label, value) in enumerate(items):
        y = 333 + 23 * i
        lines.append(f'<text x="358" y="{y}" font-size="14" fill="#78958b">{escape(str(label))}</text>')
        lines.append(f'<text x="585" y="{y}" font-size="14" fill="#d7e5df">{escape(str(value))}</text>')
    lines.append(END)
    return "\n".join(lines)


def update_card(card, items):
    pattern = re.escape(START) + r".*?" + re.escape(END)
    updated, count = re.subn(pattern, lambda _: render_stats(items), card, flags=re.DOTALL)
    if count != 1:
        raise ValueError("Expected exactly one statistics block in the SVG")
    return updated


def main():
    login = os.environ.get("PROFILE_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "eseeyuh"
    token = os.environ.get("GITHUB_TOKEN", "")
    items = get_stats(login, token)
    original = CARD.read_text(encoding="utf-8")
    updated = update_card(original, items)
    if updated != original:
        CARD.write_text(updated, encoding="utf-8")
        print("Profile card updated.")
    else:
        print("Profile card is already up to date.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"Could not update the profile card: {exc}", file=sys.stderr)
        sys.exit(1)
