"""Tests for bin/release-version: a bump PR merged into main, then tagged.

origin is a local bare repo. For the GitHub cases its URL is a
github.com one that git rewrites to the bare repo (url.insteadOf), and
`gh` is a stand-in that records each call's arguments.
"""

import pytest
from conftest import PLUGIN_DIR
from gitutil import add_script, commit_file, git, run_tool

NOTES = "demo 0.2.0: a title\n\n- First change\n- Second change"
PLUGIN_FILE = f"{PLUGIN_DIR}/.claude-plugin/plugin.json"
BY_DIR = ["--file", PLUGIN_DIR]
# Each call's arguments, separated by \037, each call ended by \036.
GH_LOGGING = """#!/bin/sh
printf '%s\\037' "$@" >> "$GH_LOG"
printf '\\036' >> "$GH_LOG"
"""
FAKE_GH = (
    GH_LOGGING
    + """\
if [ "$1 $2" = "release view" ]; then
  test -f "$GH_LOG.released"
  exit
fi
if [ "$1 $2" = "release create" ]; then
  touch "$GH_LOG.released"
fi
"""
)
FAILING_GH = GH_LOGGING + "exit 1\n"
UV_CHECK = '#!/bin/sh\necho "$@" >> uv-calls.log\nexit {status}\n'


@pytest.fixture
def merged(repo, bin_dir):
    """main with a bump PR merged by a merge commit, pushed."""
    merge_bump(repo, bin_dir, "0.2.0")
    return repo


@pytest.fixture
def github(merged, bin_dir, tmp_path, monkeypatch):
    """origin as a github.com URL, with the gh stand-in. Returns a function
    giving the gh calls made so far, each a list of arguments."""
    use_github(merged)
    add_script(bin_dir, "gh", FAKE_GH)
    log = tmp_path / "gh.log"
    monkeypatch.setenv("GH_LOG", str(log))

    def calls():
        if not log.exists():
            return []
        records = log.read_text().split("\036")
        return [r.split("\037")[:-1] for r in records if r]

    return calls


def test_tags_merge_commit_with_notes_and_pushes(merged, bin_dir, origin):
    result = release(merged, bin_dir)
    assert result.returncode == 0, result.stderr
    head = git(merged, "rev-parse", "HEAD")
    assert git(merged, "log", "-1", "--format=%P", head).count(" ") == 1  # a merge
    assert git(merged, "rev-parse", "v0.2.0^{commit}") == head
    assert git(merged, "cat-file", "-t", "v0.2.0") == "tag"
    assert tag_message(merged, "v0.2.0") == NOTES
    assert git(origin, "rev-parse", "v0.2.0^{commit}") == head
    assert git(merged, "describe", "--first-parent", "main") == "v0.2.0"
    assert "Released v0.2.0." in result.stdout
    assert "bump-version 0.2.1.dev0" in result.stdout
    assert "skip: the GitHub Release (origin is not on GitHub)" in result.stdout
    assert "create the GitHub Release" not in result.stdout


def test_dry_run_changes_nothing(merged, bin_dir, origin):
    result = release(merged, bin_dir, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "will create annotated tag v0.2.0" in result.stdout
    assert "Dry run" in result.stdout
    assert git(merged, "tag", "--list") == ""
    assert git(origin, "tag", "--list") == ""


def test_refuses_when_main_moved_during_the_pr(repo, bin_dir):
    git(repo, "switch", "-q", "-c", "feature")
    bump(repo, bin_dir, "0.2.0")
    git(repo, "switch", "-q", "main")
    commit_file(repo, "other.txt", "x\n", "Land something else")
    merge_and_push(repo, "feature")
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "more than one tree" in result.stderr
    assert git(repo, "tag", "--list") == ""


def test_refuses_when_bump_is_not_the_last_commit(repo, bin_dir):
    git(repo, "switch", "-q", "-c", "feature")
    bump(repo, bin_dir, "0.2.0")
    commit_file(repo, "late.txt", "x\n", "Change after the bump")
    git(repo, "switch", "-q", "main")
    merge_and_push(repo, "feature")
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "more than one tree" in result.stderr


def test_refuses_version_not_set_by_bump_version(repo, bin_dir):
    git(repo, "switch", "-q", "-c", "feature")
    text = (repo / "pyproject.toml").read_text().replace("0.1.0", "0.2.0")
    commit_file(repo, "pyproject.toml", text, "Edit the version by hand")
    git(repo, "switch", "-q", "main")
    merge_and_push(repo, "feature")
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "not 'Bump version to 0.2.0'" in result.stderr


def test_refuses_when_releases_disabled(repo, bin_dir):
    text = (repo / "pyproject.toml").read_text()
    text += "\n[tool.dev-workflow]\nreleases = false\n"
    commit_file(repo, "pyproject.toml", text, "Not released")
    git(repo, "push", "-q", "origin", "main")
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "releases = false" in result.stderr


def test_refuses_dev_version(repo, bin_dir):
    git(repo, "switch", "-q", "-c", "dev")
    result = run_tool("bump-version", repo, bin_dir, "0.1.1.dev0")
    assert result.returncode == 0, result.stderr
    git(repo, "switch", "-q", "main")
    merge_and_push(repo, "dev")
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "never released" in result.stderr
    assert git(repo, "tag", "--list") == ""


def test_refuses_off_main(merged, bin_dir):
    git(merged, "switch", "-q", "-c", "elsewhere")
    result = release(merged, bin_dir)
    assert result.returncode == 1
    assert "run on main" in result.stderr


def test_refuses_when_not_level_with_origin(merged, bin_dir):
    commit_file(merged, "unpushed.txt", "x\n", "Not pushed")
    result = release(merged, bin_dir)
    assert result.returncode == 1
    assert "not level with origin/main" in result.stderr


def test_refuses_stale_tracked_lockfile(repo, bin_dir):
    commit_file(repo, "uv.lock", "lock\n", "Lock")
    git(repo, "push", "-q")
    add_script(bin_dir, "uv", UV_CHECK.format(status=0))
    merge_bump(repo, bin_dir, "0.2.0")
    add_script(bin_dir, "uv", UV_CHECK.format(status=1))
    result = release(repo, bin_dir)
    assert result.returncode == 1
    assert "uv.lock is out of date" in result.stderr
    assert (repo / "uv-calls.log").read_text().splitlines()[-1] == "lock --check"
    assert git(repo, "tag", "--list") == ""


def test_refuses_tag_on_another_commit(merged, bin_dir):
    git(merged, "tag", "v0.2.0", "HEAD^")
    result = release(merged, bin_dir)
    assert result.returncode == 1
    assert "already exists on another commit" in result.stderr


def test_github_release_from_notes(merged, bin_dir, github):
    result = release(merged, bin_dir)
    assert result.returncode == 0, result.stderr
    assert github()[-1] == [
        "release", "create", "v0.2.0", "--verify-tag",
        "--title", "demo 0.2.0: a title",
        "--notes", "- First change\n- Second change",
    ]  # fmt: skip


def test_prerelease_is_marked(repo, bin_dir, tmp_path, monkeypatch):
    merge_bump(repo, bin_dir, "0.2.0b1")
    use_github(repo)
    add_script(bin_dir, "gh", FAKE_GH)
    monkeypatch.setenv("GH_LOG", str(tmp_path / "gh.log"))
    result = release(repo, bin_dir)
    assert result.returncode == 0, result.stderr
    assert "(pre-release)" in result.stdout
    assert "bump-version 0.2.0b2.dev0" in result.stdout
    assert "--prerelease" in (tmp_path / "gh.log").read_text()


def test_rerun_finishes_a_partial_release(merged, bin_dir, github, origin):
    add_script(bin_dir, "gh", FAILING_GH)
    failed = release(merged, bin_dir)
    assert failed.returncode == 1  # gh failed after the tag was pushed
    assert git(origin, "tag", "--list") == "v0.2.0"
    add_script(bin_dir, "gh", FAKE_GH)
    result = release(merged, bin_dir)
    assert result.returncode == 0, result.stderr
    assert "done: create annotated tag" in result.stdout
    assert "done: push v0.2.0" in result.stdout
    assert github()[-1][:3] == ["release", "create", "v0.2.0"]


def test_github_origin_needs_gh(merged, bin_dir):
    use_github(merged)
    result = release(merged, bin_dir)
    assert result.returncode == 1
    assert "gh is not on PATH" in result.stderr


def test_plugin_release_tags_with_plugin_name(plugin_repo, bin_dir, origin):
    merge_bump(plugin_repo, bin_dir, "0.2.0", BY_DIR)
    result = release(plugin_repo, bin_dir, *BY_DIR)
    assert result.returncode == 0, result.stderr
    head = git(plugin_repo, "rev-parse", "HEAD")
    assert git(origin, "rev-parse", "demo-v0.2.0^{commit}") == head
    assert tag_message(plugin_repo, "demo-v0.2.0") == NOTES
    assert f"bump-version --file {PLUGIN_FILE} 0.2.1-dev.0" in result.stdout


def test_plugin_refuses_prerelease(plugin_repo, bin_dir):
    merge_bump(plugin_repo, bin_dir, "0.2.0-beta.1", BY_DIR)
    result = release(plugin_repo, bin_dir, *BY_DIR)
    assert result.returncode == 1
    assert "never released" in result.stderr
    assert git(plugin_repo, "tag", "--list") == ""


def test_plugin_refuses_bump_with_pyproject_subject(plugin_repo, bin_dir):
    git(plugin_repo, "switch", "-q", "-c", "feature")
    path = plugin_repo / PLUGIN_FILE
    text = path.read_text().replace("0.1.0", "0.2.0")
    commit_file(plugin_repo, PLUGIN_FILE, text, "Bump version to 0.2.0")
    git(plugin_repo, "switch", "-q", "main")
    merge_and_push(plugin_repo, "feature")
    result = release(plugin_repo, bin_dir, f"--file={PLUGIN_FILE}")
    assert result.returncode == 1
    assert "not 'Bump demo to 0.2.0'" in result.stderr


# Helpers


def merge_bump(repo, bin_dir, version, file_args=()):
    """Bump on a branch from main and merge it back with a merge commit."""
    branch = "bump-" + version
    git(repo, "switch", "-q", "-c", branch)
    bump(repo, bin_dir, version, file_args)
    git(repo, "switch", "-q", "main")
    merge_and_push(repo, branch)


def bump(repo, bin_dir, version, file_args=()):
    notes = NOTES.replace("0.2.0", version)
    result = run_tool("bump-version", repo, bin_dir, *file_args, version, stdin=notes)
    assert result.returncode == 0, result.stderr


def merge_and_push(repo, branch):
    git(repo, "merge", "-q", "--no-ff", "-m", f"PR #1 {branch}", branch)
    git(repo, "push", "-q", "origin", "main")


def release(repo, bin_dir, *args):
    return run_tool("release-version", repo, bin_dir, *args)


def use_github(repo):
    """Give origin a github.com URL that git rewrites to the bare repo."""
    bare = git(repo, "remote", "get-url", "origin")
    url = "https://github.com/test/demo.git"
    git(repo, "config", f"url.{bare}.insteadOf", url)
    git(repo, "remote", "set-url", "origin", url)


def tag_message(repo, tag):
    return git(repo, "tag", "--list", "--format=%(contents)", tag).strip()
