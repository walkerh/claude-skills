"""Scratch repos and a scratch PATH for the dev-workflow script tests."""

import shutil

import pytest
from gitutil import commit_file, git

PYPROJECT = '[project]\nname = "demo"\nversion = "0.1.0"\n'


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
