"""Scratch repos and a scratch PATH for the dev-workflow script tests."""

import shutil

import pytest
from gitutil import commit_file, git

PYPROJECT = '[project]\nname = "demo"\nversion = "0.1.0"\n'
PLUGIN_DIR = "plugins/demo"
PLUGIN_JSON = '{\n  "name": "demo",\n  "version": "0.1.0"\n}\n'


@pytest.fixture
def bin_dir(tmp_path):
    """A PATH directory holding git; tests add stand-ins for uv and gh."""
    path = tmp_path / "bin"
    path.mkdir()
    (path / "git").symlink_to(shutil.which("git"))
    return path


@pytest.fixture
def origin(tmp_path):
    path = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(path))
    return path


@pytest.fixture
def repo(tmp_path, origin):
    """A clone of origin with pyproject.toml committed and pushed on main."""
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    git(path, "remote", "add", "origin", str(origin))
    commit_file(path, "pyproject.toml", PYPROJECT, "Initial")
    git(path, "push", "-q", "-u", "origin", "main")
    return path


@pytest.fixture
def plugin_repo(repo):
    """The scratch repo with a plugin at PLUGIN_DIR, committed and pushed,
    and a pyproject.toml whose version is not released."""
    text = PYPROJECT + "\n[tool.dev-workflow]\nreleases = false\n"
    commit_file(repo, "pyproject.toml", text, "Tooling only")
    (repo / PLUGIN_DIR / ".claude-plugin").mkdir(parents=True)
    commit_file(repo, f"{PLUGIN_DIR}/.claude-plugin/plugin.json", PLUGIN_JSON, "Plugin")
    git(repo, "push", "-q")
    return repo
