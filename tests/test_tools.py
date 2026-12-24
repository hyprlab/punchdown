"""The repository tooling: the commit-msg hook and the documentation check.
These rules are what keep the history clean, so they are tested like code."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "tools" / "git-hooks" / "commit-msg"


def hook(tmp_path, message: str) -> int:
    msg = tmp_path / "msg"
    msg.write_text(message, encoding="utf-8")
    return subprocess.run([sys.executable, str(HOOK), str(msg)], capture_output=True).returncode


@pytest.mark.parametrize(
    "message",
    [
        "feat(auth): add a sign-in throttle",
        "fix(db): keep deleted records deleted (#12)",
        "feat(auth): OAuth sign-in for Google",
        "chore(release): 1.4.0",
        "chore(release): 1.5.0-beta.1",
        "feat(api)!: rename the items endpoint",
        "docs: explain the backup command\n\nA paragraph on one line, explaining why.",
        "fix: credit a person\n\nCo-Authored-By: Jane Doe <1+jane@users.noreply.github.com>",
        "Merge branch 'main' into beta",
        'Revert "feat: something"',
    ],
)
def test_commit_messages_accepted(tmp_path, message):
    assert hook(tmp_path, message) == 0


@pytest.mark.parametrize(
    "message",
    [
        "Add a sign-in throttle",
        "feat(auth): Add a sign-in throttle",
        "feat(auth): add a sign-in throttle.",
        "feat: " + "x" * 80,
        "fix: thing\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
        "fix: thing\n\nGenerated with Claude Code",
        "fix: thing\n\nClaude-Session: abc",
        "fix: thing — with a dash",
        "fix: thing\n\n" + "word " * 101,
        "fix: thing\nA body with no blank line before it.",
        "Merge branch 'x'\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
    ],
)
def test_commit_messages_refused(tmp_path, message):
    assert hook(tmp_path, message) == 1


def test_documentation_check_passes():
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check-docs.py")], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_a_named_version_goes_through_only_when_forced(tmp_path):
    """With nothing since the last release that calls for one, prepare-release
    stops, unless a version is named with FORCE_VERSION=1."""
    (tmp_path / "tools").mkdir()
    for name in ("prepare-release.sh", "next-version.sh"):
        (tmp_path / "tools" / name).write_bytes((ROOT / "tools" / name).read_bytes())
        (tmp_path / "tools" / name).chmod(0o755)
    # Past the version gate, the docs are checked first: stop there.
    (tmp_path / "tools" / "check-docs.py").write_text("import sys\nsys.exit('past the gate')\n")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "__init__.py").write_text('__version__ = "1.0.0"\n')
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n")

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    git("config", "core.hooksPath", "tools/git-hooks")
    git("add", "-A")
    git("commit", "-q", "-m", "chore(release): 1.0.0")
    git("tag", "v1.0.0")
    git("commit", "-q", "--allow-empty", "-m", "chore(ui): sync the UI kit")

    def prepare(*args, force=False):
        env = {**os.environ, "FORCE_VERSION": "1" if force else "0"}
        script = tmp_path / "tools" / "prepare-release.sh"
        return subprocess.run([str(script), *args], cwd=tmp_path, capture_output=True, text=True, env=env)

    assert "calls for a release" in prepare("stable").stderr
    assert "calls for a release" in prepare("stable", "1.0.1").stderr
    forced = prepare("stable", "1.0.1", force=True)
    assert "past the gate" in forced.stderr, forced.stderr
