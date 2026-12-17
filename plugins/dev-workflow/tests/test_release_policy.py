"""Tests for scripts/release_policy.py: how merge-pr classifies a PR."""

import pytest
from release_policy import (
    DEV,
    NO_VERSION,
    NOT_RELEASE,
    RELEASE,
    UNCHANGED,
    classify,
    classify_plugin,
)

BUILD = {"requires": ["uv_build"], "build-backend": "uv_build"}


def test_release_with_build_system():
    verdict = classify(pyproject("0.1.0"), pyproject("0.2.0", build=True), False, "x")
    assert (verdict.kind, verdict.old, verdict.new) == (RELEASE, "0.1.0", "0.2.0")
    assert verdict.warnings == []


def test_release_with_v_tags_on_origin():
    verdict = classify(pyproject("0.1.0"), pyproject("0.2.0"), True, "x")
    assert verdict.kind == RELEASE


def test_release_with_bump_at_head():
    verdict = classify(
        pyproject("0.1.0"), pyproject("0.2.0"), False, "Bump version to 0.2.0"
    )
    assert verdict.kind == RELEASE


def test_release_forced_by_setting():
    new = pyproject("0.2.0", releases=True)
    assert classify(pyproject("0.1.0"), new, False, "x").kind == RELEASE


def test_change_without_evidence_warns():
    verdict = classify(pyproject("0.1.4"), pyproject("0.1.5"), False, "Lint")
    assert verdict.kind == NOT_RELEASE
    assert len(verdict.warnings) == 1
    assert "releases = false" in verdict.warnings[0]


def test_releases_false_overrides_evidence_quietly():
    new = pyproject("0.1.5", build=True, releases=False)
    verdict = classify(pyproject("0.1.4"), new, True, "Lint")
    assert verdict.kind == NOT_RELEASE
    assert verdict.warnings == []


def test_releases_false_with_bump_at_head_warns():
    new = pyproject("0.2.0", releases=False)
    verdict = classify(pyproject("0.1.0"), new, False, "Bump version to 0.2.0")
    assert verdict.kind == NOT_RELEASE
    assert "remove that setting" in verdict.warnings[0]


def test_dev_version_is_not_a_release():
    verdict = classify(pyproject("0.2.0"), pyproject("0.2.1.dev0"), True, "x")
    assert verdict.kind == DEV


@pytest.mark.parametrize(
    ("new", "has_v_tags", "releases"),
    [
        (("0.2.0", True, None), False, True),
        (("0.2.0", False, None), True, True),
        (("0.2.0", False, None), False, False),
        (("0.2.0", True, False), True, False),
    ],
)
def test_unchanged_version_releases_flag(new, has_v_tags, releases):
    version, build, setting = new
    pp = pyproject(version, build=build, releases=setting)
    verdict = classify(pp, pp, has_v_tags, "x")
    assert verdict.kind == UNCHANGED
    assert verdict.releases is releases


@pytest.mark.parametrize("new", [None, {"project": {"name": "demo"}}])
def test_no_version_trusts_the_caller(new):
    assert classify(pyproject("0.1.0"), new, True, "x").kind == NO_VERSION


def test_first_version_is_classified_against_none():
    verdict = classify(None, pyproject("0.1.0", build=True), False, "x")
    assert (verdict.kind, verdict.old) == (RELEASE, None)


def test_bad_setting_raises():
    new = pyproject("0.2.0")
    new["tool"] = {"dev-workflow": {"releases": "no"}}
    with pytest.raises(ValueError, match="true or false"):
        classify(pyproject("0.1.0"), new, False, "x")


@pytest.mark.parametrize(
    ("old", "new", "kind"),
    [
        ("0.2.0-beta.1", "0.2.0", RELEASE),
        (None, "0.1.0", RELEASE),
        ("0.2.0", "0.2.1-dev.0", DEV),
        ("0.2.0", "0.3.0-beta.1", DEV),
        ("0.2.0", "0.2.0", UNCHANGED),
        ("0.2.0", None, NO_VERSION),
        ("0.2.0", "0.2.1+build.5", RELEASE),
    ],
)
def test_classify_plugin(old, new, kind):
    verdict = classify_plugin(old, new)
    assert verdict.kind == kind
    if kind != NO_VERSION:
        assert verdict.releases is True


# Helpers


def pyproject(version, build=False, releases=None):
    data = {"project": {"name": "demo", "version": version}}
    if build:
        data["build-system"] = BUILD
    if releases is not None:
        data["tool"] = {"dev-workflow": {"releases": releases}}
    return data
