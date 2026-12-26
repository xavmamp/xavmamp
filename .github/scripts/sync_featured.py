import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

OWNER = "xavmamp"
API_URL = f"https://api.github.com/users/{OWNER}/repos"
PAGE_SIZE = 100

readme = Path("README.md")
lines = readme.read_text(encoding="utf-8").splitlines(keepends=True)

heading = "### 📂 Featured Projects"
start = next(i for i, line in enumerate(lines) if line.strip() == heading)
table = next(
    i for i in range(start + 1, len(lines))
    if lines[i].strip() == "| Project | Description |"
)

row_pattern = re.compile(
    r"\|\s*\*\*\[(?P<label>[^\]]+)\]"
    r"\(https://github\.com/"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)"
    r"\)\*\*\s*\|.*\|\s*"
)

index = table + 2
end = index
existing_order = []
labels = {}
while end < len(lines) and lines[end].startswith("|"):
    match = row_pattern.fullmatch(lines[end].rstrip("\r\n"))
    if not match:
        raise ValueError(f"Unexpected featured project row: {lines[end]}")

    if match.group("owner").casefold() == OWNER.casefold():
        repo_key = match.group("repo").casefold()
        existing_order.append(repo_key)
        labels[repo_key] = match.group("label")
    end += 1


def fetch_owned_repositories():
    repositories = []
    page = 1
    while True:
        query = urllib.parse.urlencode(
            {"type": "owner", "per_page": PAGE_SIZE, "page": page}
        )
        request = urllib.request.Request(
            f"{API_URL}?{query}",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "featured-projects-sync",
            },
        )
        with urllib.request.urlopen(request) as response:
            page_repositories = json.load(response)

        if not isinstance(page_repositories, list):
            raise ValueError("GitHub returned an unexpected repository list")

        repositories.extend(
            repository
            for repository in page_repositories
            if repository.get("owner", {}).get("login", "").casefold()
            == OWNER.casefold()
            and not repository.get("private", False)
            and repository.get("name", "").casefold() != OWNER.casefold()
        )
        if len(page_repositories) < PAGE_SIZE:
            return repositories
        page += 1


repositories = fetch_owned_repositories()
repositories_by_name = {
    repository["name"].casefold(): repository for repository in repositories
}
ordered_names = list(dict.fromkeys(
    name for name in existing_order if name in repositories_by_name
))
ordered_names.extend(sorted(set(repositories_by_name) - set(ordered_names)))

rows = []
for name in ordered_names:
    repository = repositories_by_name[name]
    label = labels.get(name, repository["name"])
    description = " ".join(
        (repository.get("description") or "No description provided.").split()
    )
    description = html.escape(description, quote=False).replace("|", "&#124;")
    project = f"**[{label}](https://github.com/{OWNER}/{repository['name']})**"
    rows.append(f"| {project} | {description} |\n")

lines[table + 2:end] = rows
readme.write_text("".join(lines), encoding="utf-8")
