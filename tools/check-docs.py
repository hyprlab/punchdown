#!/usr/bin/env python3
"""Check the documentation's shape and every link in it.

Run it after touching any .md. It is fast, has no dependencies, and a release
does not go out while it fails (docs/RELEASING.md).

  1. Every relative link and #anchor in the repository resolves.
  2. Every docs/*.md is listed in docs/README.md, so nothing becomes a file
     nobody will find.
  3. docs/ holds Markdown only; artwork belongs in data/repo/.
  4. The README stays a front door: at most README_MAX_LINES lines.
  5. CHANGELOG.md keeps an "## Unreleased" section, its version headings are
     valid SemVer, newest first, and none repeats.
  6. The newest CHANGELOG version equals the project's version (Cargo.toml's
     [package] version, or __version__ in a Python package), when it has one.
  7. docs/RELEASE_NOTES.md, where a project keeps one, has a newest
     "## What's new in" section in the release notes shape: the groups below,
     in order, of one-line items, with no bold and no prose.
  8. Optionally (NO_EM_DASHES), no em dash in the documentation outside the
     changelog and the release notes.

Markdown that git ignores or excludes (CLAUDE.md, AGENTS.md and .claude/ are
local only) is skipped. This file comes from the hypragents repository; adjust
the constants below for the project rather than loosening a check.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_MAX_LINES = 200
NO_EM_DASHES = False
EM_DASH_OK = {"CHANGELOG.md", "RELEASE_NOTES.md"}
NOTES_GROUPS = ["### New features:", "### Changes:", "### Fixes:", "### Translations:"]
NOTES_ITEM_MAX = 90
SEMVER = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
LINK = re.compile(
    r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\""
)
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*$", re.M)
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
INLINE_CODE = re.compile(r"`[^`\n]*`")
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    ".claude",
    ".pytest_cache",
    "var",
}

problems: list[str] = []


def fail(message: str) -> None:
    problems.append(message)


def markdown_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        files = [ROOT / name for name in out]
    except (OSError, subprocess.CalledProcessError):
        files = list(ROOT.rglob("*.md"))  # not a git repository yet
    return sorted(
        p
        for p in files
        if p.exists() and p.name not in ("CLAUDE.md", "AGENTS.md") and not SKIP_DIRS & set(p.relative_to(ROOT).parts)
    )


def slugify(heading: str) -> str:
    """GitHub's anchor rule: lower case, punctuation dropped, spaces to dashes."""
    text = re.sub(r"<[^>]+>|`", "", heading).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


_anchor_cache: dict[Path, set[str]] = {}


def anchors(path: Path) -> set[str]:
    if path not in _anchor_cache:
        text = FENCE.sub("", path.read_text(encoding="utf-8"))
        seen: dict[str, int] = {}
        found = set()
        for heading in HEADING.findall(text):
            slug = slugify(heading)
            n = seen.get(slug, 0)
            found.add(slug if n == 0 else f"{slug}-{n}")
            seen[slug] = n + 1
        found |= set(re.findall(r'<a\s+(?:name|id)="([^"]+)"', text))
        _anchor_cache[path] = found
    return _anchor_cache[path]


def check_links(files: list[Path]) -> None:
    for path in files:
        rel = path.relative_to(ROOT)
        text = INLINE_CODE.sub("", FENCE.sub("", path.read_text(encoding="utf-8")))
        for groups in LINK.findall(text):
            target = next(g for g in groups if g)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                continue  # http:, https:, mailto: and friends
            head, _, fragment = target.partition("#")
            dest = path if not head else (path.parent / head).resolve()
            if not dest.exists():
                fail(f"{rel}: link to {head}, which does not exist")
                continue
            if fragment and dest.suffix == ".md" and fragment.lower() not in anchors(dest):
                fail(f"{rel}: #{fragment} is not a heading in {dest.relative_to(ROOT)}")


def check_docs_dir() -> None:
    docs = ROOT / "docs"
    if not docs.is_dir():
        return
    index = docs / "README.md"
    if not index.exists():
        fail("docs/README.md is missing; it is the index of docs/")
        return
    listed = index.read_text(encoding="utf-8")
    for path in sorted(docs.glob("*.md")):
        if path.name != "README.md" and f"({path.name})" not in listed:
            fail(f"docs/{path.name} is not linked from docs/README.md")
    for path in docs.rglob("*"):
        if path.is_file() and path.suffix != ".md":
            fail(f"{path.relative_to(ROOT)}: docs/ holds Markdown only; artwork goes in data/repo/")


def check_readme() -> None:
    readme = ROOT / "README.md"
    if not readme.exists():
        fail("README.md is missing")
        return
    n = len(readme.read_text(encoding="utf-8").splitlines())
    if n > README_MAX_LINES:
        fail(f"README.md is {n} lines; the limit is {README_MAX_LINES}. Move the detail into docs/")


def sort_key(version: str):
    m = SEMVER.match(version)
    core = tuple(int(m.group(i)) for i in (1, 2, 3))
    if m.group(4) is None:
        return core + (1,)  # a release outranks its prereleases
    ids = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in m.group(4).split("."))
    return core + (0,) + ids


def check_changelog() -> str | None:
    path = ROOT / "CHANGELOG.md"
    if not path.exists():
        fail("CHANGELOG.md is missing")
        return None
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^## Unreleased\s*$", text, re.M):
        fail("CHANGELOG.md has no '## Unreleased' section")
    versions = []
    for heading in re.findall(r"^##\s+\[?([^\]\s]+)\]?", text, re.M):
        if heading == "Unreleased":
            continue
        if not SEMVER.match(heading):
            fail(f"CHANGELOG.md: '{heading}' is not a SemVer version")
        else:
            versions.append(heading)
    if len(set(versions)) != len(versions):
        fail("CHANGELOG.md has a version heading more than once")
    if versions != sorted(versions, key=sort_key, reverse=True):
        fail("CHANGELOG.md versions are not newest first")
    return versions[0] if versions else None


def project_version() -> tuple[str, str] | None:
    cargo = ROOT / "Cargo.toml"
    if cargo.exists():
        m = re.search(r'^\[package\][^\[]*?^version\s*=\s*"([^"]+)"', cargo.read_text(), re.M | re.S)
        if m:
            return "Cargo.toml", m.group(1)
    inits = [p for p in ROOT.glob("*/__init__.py") if p.parent.name not in ("tests", "tools")]
    for init in inits:
        m = re.search(r'^__version__\s*=\s*"([^"]+)"', init.read_text(), re.M)
        if m:
            return str(init.relative_to(ROOT)), m.group(1)
    return None


def check_version(newest: str | None) -> None:
    found = project_version()
    if found and newest and found[1] != newest:
        fail(f"{found[0]} says {found[1]} but CHANGELOG.md's newest section is {newest}")


def check_release_notes() -> None:
    """The newest section only: the older ones are a record of what was published."""
    path = ROOT / "docs" / "RELEASE_NOTES.md"
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("## What's new in ")), None)
    if start is None:
        fail("docs/RELEASE_NOTES.md has no \"## What's new in\" section")
        return
    seen: list[str] = []
    items = 0
    for i in range(start + 1, len(lines)):
        line, where = lines[i], f"docs/RELEASE_NOTES.md:{i + 1}"
        if line.startswith("## "):
            break
        if not line.strip():
            continue
        if "**" in line or "__" in line:
            fail(f"{where}: no bold in the release notes")
        if line in NOTES_GROUPS:
            if line in seen or any(NOTES_GROUPS.index(g) > NOTES_GROUPS.index(line) for g in seen):
                fail(f"{where}: groups go once each, in the order {NOTES_GROUPS}")
            seen.append(line)
        elif line.startswith("- "):
            if not seen:
                fail(f"{where}: an item goes under one of {NOTES_GROUPS}")
            if len(line) > NOTES_ITEM_MAX:
                fail(f"{where}: item over {NOTES_ITEM_MAX} characters; the detail is for CHANGELOG.md")
            items += 1
        else:
            fail(f"{where}: only the group headings and one-line \"- \" items: {line[:40]}")
    if items == 0:
        fail("docs/RELEASE_NOTES.md: the newest section lists nothing")


def check_em_dashes(files: list[Path]) -> None:
    if not NO_EM_DASHES:
        return
    for path in files:
        if path.name in EM_DASH_OK:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "\u2014" in line:
                fail(f"{path.relative_to(ROOT)}:{n}: em dash; a colon, a comma or a full stop replaces it")


def main() -> int:
    files = markdown_files()
    check_links(files)
    check_docs_dir()
    check_readme()
    check_version(check_changelog())
    check_release_notes()
    check_em_dashes(files)
    if problems:
        for problem in problems:
            print(f"check-docs: {problem}", file=sys.stderr)
        print(f"check-docs: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"check-docs: {len(files)} Markdown files, all good")
    return 0


if __name__ == "__main__":
    sys.exit(main())
