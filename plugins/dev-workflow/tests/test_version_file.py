"""Tests for bin/version_file.py: naming and version rules per file kind."""

import json

import pytest
from version_file import VersionFile

PLUGIN_JSON = """{
  "name": "demo-plugin",
  "description": "A plugin",
  "version": "0.2.0-beta.1",
  "author": {
    "name": "Test"
  }
}
"""


@pytest.fixture
def pyproject():
    return VersionFile()


@pytest.fixture
def plugin(tmp_path):
    path = tmp_path / "demo" / ".claude-plugin" / "plugin.json"
    path.parent.mkdir(parents=True)
    path.write_text(PLUGIN_JSON)
    return VersionFile(tmp_path / "demo")


def test_plugin_directory_finds_plugin_json(plugin):
    assert plugin.plugin
    assert plugin.path.name == "plugin.json"
    assert plugin.name == "demo-plugin"


def test_plugin_naming(plugin):
    assert plugin.tag("0.2.0") == "demo-plugin-v0.2.0"
    assert plugin.bump_subject("0.2.0") == "Bump demo-plugin to 0.2.0"
    assert plugin.start_subject("0.2.1-dev.0") == "Start demo-plugin 0.2.1-dev.0"
    assert plugin.bump_command("1.0.0").startswith("bump-version --file ")


def test_pyproject_naming(pyproject):
    assert pyproject.tag("0.2.0") == "v0.2.0"
    assert pyproject.bump_subject("0.2.0") == "Bump version to 0.2.0"
    assert pyproject.start_subject("0.2.1.dev0") == "Start 0.2.1.dev0"
    assert pyproject.bump_command("0.2.1.dev0") == "bump-version 0.2.1.dev0"


def test_plugin_version_edit_keeps_formatting(plugin):
    text = plugin.with_version(PLUGIN_JSON, "0.2.0")
    assert plugin.version_in(text) == "0.2.0"
    assert text == PLUGIN_JSON.replace("0.2.0-beta.1", "0.2.0")
    assert json.loads(text)["author"] == {"name": "Test"}


@pytest.mark.parametrize(
    ("version", "dev"),
    [("0.2.0", False), ("0.2.0-beta.1", True), ("0.2.1-dev.0", True)],
)
def test_plugin_prereleases_are_never_released(plugin, version, dev):
    assert plugin.is_dev(version) is dev
    assert plugin.is_prerelease(version) is False


@pytest.mark.parametrize("version", ["0.2.0.dev0", "0.2.0b1", "0.2"])
def test_plugin_refuses_non_semver(plugin, version):
    assert "not SemVer" in plugin.version_problem(version)


def test_tag_v_is_refused(plugin, pyproject):
    assert "without the tag's v" in plugin.version_problem("v0.2.0")
    assert "without the tag's v" in pyproject.version_problem("v0.2.0")


@pytest.mark.parametrize(
    ("version", "expected"),
    [("0.2.0", "0.2.1-dev.0"), ("1.0.9", "1.0.10-dev.0"), ("1.0.0-beta.1", None)],
)
def test_plugin_next_dev_version(plugin, version, expected):
    assert plugin.next_dev_version(version) == expected


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("0.2.0", "0.2.1.dev0"),
        ("1.0", "1.0.1.dev0"),
        ("3", "3.0.1.dev0"),
        ("1.2.3rc1", "1.2.3rc2.dev0"),
        ("2.0.0b9", "2.0.0b10.dev0"),
        ("1.2.3.post1", None),
    ],
)
def test_pyproject_next_dev_version(pyproject, version, expected):
    assert pyproject.next_dev_version(version) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[tool.dev-workflow]\nreleases = false\n", True),
        ("[ tool.dev-workflow ]\nreleases=false  # tooling only\n", True),
        ('[project]\nname = "x"\n\n[tool.dev-workflow]\nreleases = false\n', True),
        ("[tool.dev-workflow]\nreleases = true\n", False),
        ("[tool.other]\nreleases = false\n", False),
        ("# [tool.dev-workflow]\nreleases = false\n", False),
        ('[project]\nname = "x"\n', False),
    ],
)
def test_releases_disabled(pyproject, text, expected):
    assert pyproject.releases_disabled(text) is expected
