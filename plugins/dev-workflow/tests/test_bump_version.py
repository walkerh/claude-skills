"""Tests for bin/bump-version, run as a command in a scratch git repo.

`uv` is a stand-in script on PATH, so the tests check what bump-version
does with uv.lock without resolving anything.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "bin" / "bump-version"

PYPROJECT = '[project]\nname = "demo"\nversion = "0.1.0"\n'
FAKE_UV = """#!/bin/sh
echo "$@" >> uv-calls.log
sed 's/^version = .*/version = "bumped"/' uv.lock > uv.lock.new
mv uv.lock.new uv.lock
"""
FAILING_UV = "#!/bin/sh\necho 'resolution failed' >&2\nexit 1\n"


@pytest.fixture
def repo(tmp_path):
    """A git repo with a committed pyproject.toml, isolated from the
    user's git config (hooks, signing)."""
    path = tmp_path / "repo"
    path.mkdir()
    (path / "pyproject.toml").write_text(PYPROJECT)
    git(path, "init", "-q")
    git(path, "add", "pyproject.toml")
    git(path, "commit", "-q", "-m", "Initial")
    return path


@pytest.fixture
def bin_dir(tmp_path):
    """A PATH directory holding git and, if a test adds one, a fake uv."""
    path = tmp_path / "bin"
    path.mkdir()
    (path / "git").symlink_to(shutil.which("git"))
    return path


def test_bump_without_uv_lock(repo, bin_dir):
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert 'version = "0.2.0"' in (repo / "pyproject.toml").read_text()
    assert changed_files(repo) == ["pyproject.toml"]
    assert tag_message(repo, "v0.2.0") == "Notes"


def test_bump_locks_and_commits_tracked_uv_lock(repo, bin_dir):
    track_uv_lock(repo)
    add_uv(bin_dir, FAKE_UV)
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert (repo / "uv-calls.log").read_text() == "lock\n"
    assert changed_files(repo) == ["pyproject.toml", "uv.lock"]
    assert git(repo, "status", "--porcelain", "--untracked-files=no") == ""
    assert tag_message(repo, "v0.2.0") == "Notes"


def test_untracked_uv_lock_is_left_alone(repo, bin_dir):
    (repo / "uv.lock").write_text('version = "0.1.0"\n')
    add_uv(bin_dir, FAKE_UV)
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert not (repo / "uv-calls.log").exists()
    assert changed_files(repo) == ["pyproject.toml"]


def test_failed_uv_lock_restores_pyproject(repo, bin_dir):
    track_uv_lock(repo)
    add_uv(bin_dir, FAILING_UV)
    head = git(repo, "rev-parse", "HEAD")
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "uv lock failed" in result.stderr
    assert (repo / "pyproject.toml").read_text() == PYPROJECT
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "tag", "--list") == ""


def test_missing_uv_fails_before_editing(repo, bin_dir):
    track_uv_lock(repo)
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "uv is not on PATH" in result.stderr
    assert (repo / "pyproject.toml").read_text() == PYPROJECT


# Helpers


def bump(repo, bin_dir, version, message="Notes"):
    return subprocess.run(
        [sys.executable, str(TOOL), version],
        cwd=repo,
        env=git_env(bin_dir),
        input=message,
        capture_output=True,
        text=True,
        check=False,
    )


def track_uv_lock(repo):
    (repo / "uv.lock").write_text('version = "0.1.0"\n')
    git(repo, "add", "uv.lock")
    git(repo, "commit", "-q", "-m", "Lock")


def add_uv(bin_dir, script):
    uv = bin_dir / "uv"
    uv.write_text(script)
    uv.chmod(0o755)


def changed_files(repo):
    out = git(repo, "show", "--name-only", "--format=", "HEAD")
    return sorted(out.split())


def tag_message(repo, tag):
    return git(repo, "tag", "--list", "--format=%(contents)", tag).strip()


def git(repo, *args):
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=git_env(None),
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def git_env(bin_dir):
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    if bin_dir is not None:
        env["PATH"] = f"{bin_dir}:/bin:/usr/bin"
    return env
