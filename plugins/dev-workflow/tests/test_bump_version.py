"""Tests for bin/bump-version, run as a command in a scratch git repo.

`uv` is a stand-in script on PATH, so the tests check what bump-version
does with uv.lock without resolving anything.
"""

import pytest
from conftest import PLUGIN_DIR, PLUGIN_JSON, PYPROJECT
from gitutil import add_script, commit_file, git, run_tool

NOTES = "demo 0.2.0\n\n- A change"
PLUGIN_FILE = f"{PLUGIN_DIR}/.claude-plugin/plugin.json"
BY_DIR = ["--file", PLUGIN_DIR]
FAKE_UV = """#!/bin/sh
echo "$@" >> uv-calls.log
sed 's/^version = .*/version = "bumped"/' uv.lock > uv.lock.new
mv uv.lock.new uv.lock
"""
FAILING_UV = "#!/bin/sh\necho 'resolution failed' >&2\nexit 1\n"


@pytest.fixture
def branch(repo):
    """The scratch repo on a PR branch."""
    git(repo, "switch", "-q", "-c", "feature")
    return repo


def test_bump_commits_version_with_notes_and_no_tag(branch, bin_dir):
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert 'version = "0.2.0"' in (branch / "pyproject.toml").read_text()
    assert changed_files(branch) == ["pyproject.toml"]
    assert git(branch, "log", "-1", "--format=%s") == "Bump version to 0.2.0"
    assert git(branch, "log", "-1", "--format=%b").strip() == NOTES
    assert git(branch, "tag", "--list") == ""


def test_dev_version_starts_without_notes(branch, bin_dir):
    result = bump(branch, bin_dir, "0.1.1.dev0", notes="")
    assert result.returncode == 0, result.stderr
    assert 'version = "0.1.1.dev0"' in (branch / "pyproject.toml").read_text()
    assert git(branch, "log", "-1", "--format=%s") == "Start 0.1.1.dev0"
    assert "after 0.1.0" in git(branch, "log", "-1", "--format=%b")


def test_dev_version_takes_no_notes_file(branch, bin_dir, tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text(NOTES)
    result = run_tool("bump-version", branch, bin_dir, "0.1.1.dev0", str(notes))
    assert result.returncode == 1
    assert "takes no release notes" in result.stderr


def test_bump_locks_and_commits_tracked_uv_lock(branch, bin_dir):
    track_uv_lock(branch)
    add_script(bin_dir, "uv", FAKE_UV)
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert (branch / "uv-calls.log").read_text() == "lock\n"
    assert changed_files(branch) == ["pyproject.toml", "uv.lock"]
    assert git(branch, "status", "--porcelain", "--untracked-files=no") == ""


def test_untracked_uv_lock_is_left_alone(branch, bin_dir):
    (branch / "uv.lock").write_text('version = "0.1.0"\n')
    add_script(bin_dir, "uv", FAKE_UV)
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 0, result.stderr
    assert not (branch / "uv-calls.log").exists()
    assert changed_files(branch) == ["pyproject.toml"]


def test_failed_uv_lock_restores_pyproject(branch, bin_dir):
    track_uv_lock(branch)
    add_script(bin_dir, "uv", FAILING_UV)
    head = git(branch, "rev-parse", "HEAD")
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "uv lock failed" in result.stderr
    assert (branch / "pyproject.toml").read_text() == PYPROJECT
    assert git(branch, "rev-parse", "HEAD") == head


def test_missing_uv_fails_before_editing(branch, bin_dir):
    track_uv_lock(branch)
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "uv is not on PATH" in result.stderr
    assert (branch / "pyproject.toml").read_text() == PYPROJECT


def test_refuses_on_main(repo, bin_dir):
    result = bump(repo, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "PR branch" in result.stderr
    assert (repo / "pyproject.toml").read_text() == PYPROJECT


def test_refuses_with_uncommitted_changes(branch, bin_dir):
    (branch / "pyproject.toml").write_text(PYPROJECT + "# edit\n")
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "uncommitted" in result.stderr


def test_refuses_existing_tag(branch, bin_dir):
    git(branch, "tag", "v0.2.0")
    result = bump(branch, bin_dir, "0.2.0")
    assert result.returncode == 1
    assert "already exists" in result.stderr


@pytest.mark.parametrize("version", ["0.2.0", "0.1.1.dev0"])
def test_refuses_when_releases_disabled(branch, bin_dir, version):
    text = PYPROJECT + "\n[tool.dev-workflow]\nreleases = false\n"
    commit_file(branch, "pyproject.toml", text, "Not released")
    result = bump(branch, bin_dir, version)
    assert result.returncode == 1
    assert "releases = false" in result.stderr
    assert (branch / "pyproject.toml").read_text() == text


@pytest.mark.parametrize(
    ("version", "notes", "message"),
    [
        ("v0.2.0", NOTES, "without the tag's v"),
        ("0.1.0", NOTES, "already 0.1.0"),
        ("0.2.0", "  \n", "notes are empty"),
    ],
)
def test_refuses_bad_input(branch, bin_dir, version, notes, message):
    result = bump(branch, bin_dir, version, notes)
    assert result.returncode == 1
    assert message in result.stderr


def test_plugin_bump_by_directory(plugin_repo, bin_dir):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    result = bump(plugin_repo, bin_dir, "0.2.0", file_args=BY_DIR)
    assert result.returncode == 0, result.stderr
    assert (plugin_repo / PLUGIN_FILE).read_text() == PLUGIN_JSON.replace(
        "0.1.0", "0.2.0"
    )
    assert changed_files(plugin_repo) == [PLUGIN_FILE]
    assert git(plugin_repo, "log", "-1", "--format=%s") == "Bump demo to 0.2.0"
    assert git(plugin_repo, "log", "-1", "--format=%b").strip() == NOTES


def test_plugin_prerelease_starts_without_notes(plugin_repo, bin_dir):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    result = bump(plugin_repo, bin_dir, "0.2.0-beta.1", "", [f"--file={PLUGIN_FILE}"])
    assert result.returncode == 0, result.stderr
    assert git(plugin_repo, "log", "-1", "--format=%s") == "Start demo 0.2.0-beta.1"


def test_plugin_bump_ignores_tracked_uv_lock(plugin_repo, bin_dir):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    track_uv_lock(plugin_repo)
    result = bump(plugin_repo, bin_dir, "0.2.0", file_args=BY_DIR)
    assert result.returncode == 0, result.stderr
    assert changed_files(plugin_repo) == [PLUGIN_FILE]


@pytest.mark.parametrize(
    ("version", "message"),
    [("0.2.0.dev0", "not SemVer"), ("0.2.0b1", "not SemVer")],
)
def test_plugin_refuses_pep440(plugin_repo, bin_dir, version, message):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    result = bump(plugin_repo, bin_dir, version, file_args=BY_DIR)
    assert result.returncode == 1
    assert message in result.stderr


def test_plugin_refuses_existing_plugin_tag(plugin_repo, bin_dir):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    git(plugin_repo, "tag", "demo-v0.2.0")
    result = bump(plugin_repo, bin_dir, "0.2.0", file_args=BY_DIR)
    assert result.returncode == 1
    assert "tag demo-v0.2.0 already exists" in result.stderr


# Helpers


def bump(repo, bin_dir, version, notes=NOTES, file_args=()):
    return run_tool("bump-version", repo, bin_dir, *file_args, version, stdin=notes)


def track_uv_lock(repo):
    commit_file(repo, "uv.lock", 'version = "0.1.0"\n', "Lock")


def changed_files(repo):
    out = git(repo, "show", "--name-only", "--format=", "HEAD")
    return sorted(out.split())
