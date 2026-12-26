import html
import json
import os
import re
import urllib.request
from pathlib import Path

readme = Path("README.md")
lines = readme.read_text(encoding="utf-8").splitlines(keepends=True)

heading = "### 📂 Featured Projects"
start = next(i for i, line in enumerate(lines) if line.strip() == heading)
table = next(
    i for i in range(start + 1, len(lines))
    if lines[i].strip() == "| Project | Description |"
)

row_pattern = re.compile(
    r"\|\s*(?P<project>\*\*\[[^\]]+\]"
    r"\(https://github\.com/"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)"
    r"\)\*\*)\s*\|.*\|\s*"
)

index = table + 2
count = 0

while index < len(lines) and lines[index].startswith("|"):
    match = row_pattern.fullmatch(lines[index].rstrip("\r\n"))
    if not match:
        raise ValueError(f"Unexpected featured project row: {lines[index]}")

    owner = match.group("owner")
    repo = match.group("repo")
    request = urllib.request.Request(
        f"https://api.github.com/repos/{owner}/{repo}",
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "featured-projects-sync",
        },
    )
    with urllib.request.urlopen(request) as response:
        description = json.load(response)["description"]

    if not description:
        raise ValueError(f"{owner}/{repo} has no GitHub description")

    description = html.escape(" ".join(description.split()), quote=False)
    description = description.replace("|", "&#124;")
    lines[index] = f"| {match.group('project')} | {description} |\n"
    index += 1
    count += 1

if not count:
    raise ValueError("No featured project rows found")

readme.write_text("".join(lines), encoding="utf-8")
