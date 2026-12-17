"""Decide whether a PR's version change is a release, for merge-pr.

Standard library only, and apart from merge-pr's CLI, so the tests need
neither click nor plumbum.

A project releases from pyproject.toml when there is evidence of it: a
[build-system] table, v* tags on origin, or a "Bump version to VERSION"
commit as the PR's head. A [tool.dev-workflow] releases setting
overrides the evidence either way.

A Claude Code plugin (.claude-plugin/plugin.json) always releases: a
change to a release version is a release PR, and a change to a SemVer
pre-release starts a working version.
"""

import re
from dataclasses import dataclass, field

# Verdict kinds
NO_VERSION = "no-version"  # no pyproject.toml or no version: trust the caller
UNCHANGED = "unchanged"  # version unchanged
DEV = "dev"  # starts a development version
RELEASE = "release"  # a release PR: check its shape
NOT_RELEASE = "not-release"  # version changed, but not as a release


@dataclass
class Verdict:
    kind: str
    old: str | None = None
    new: str | None = None
    # For UNCHANGED: whether to refuse commits under a released version.
    releases: bool = False
    warnings: list[str] = field(default_factory=list)


def classify(
    old: dict | None, new: dict | None, has_v_tags: bool, head_subject: str
) -> Verdict:
    """Classify a PR from pyproject.toml parsed at origin/main (old) and at
    HEAD (new), each None if absent or unparseable."""
    new_version = project_version(new)
    if new_version is None:
        return Verdict(NO_VERSION)
    old_version = project_version(old)
    bump_head = head_subject == f"Bump version to {new_version}"
    setting = releases_setting(new)
    if setting is None:
        releasing = "build-system" in new or has_v_tags or bump_head
    else:
        releasing = setting
    verdict = Verdict(UNCHANGED, old_version, new_version, releasing)

    if new_version == old_version:
        return verdict
    if is_dev(new_version):
        verdict.kind = DEV
        return verdict
    if releasing:
        verdict.kind = RELEASE
        return verdict
    verdict.kind = NOT_RELEASE
    if setting is False:
        if bump_head:
            verdict.warnings.append(
                f"the last commit is {head_subject!r}, but "
                "[tool.dev-workflow] releases = false; if this is a release, "
                "remove that setting"
            )
    else:
        verdict.warnings.append(
            "the version changed, but nothing marks this project as "
            "releasing from pyproject.toml (no [build-system], no v* tags "
            "on origin, no bump commit at the head); set "
            "[tool.dev-workflow] releases = false to say so"
        )
    return verdict


def classify_plugin(old: str | None, new: str | None) -> Verdict:
    """Classify a plugin's version change from its plugin.json version at
    origin/main (old) and at HEAD (new), each None if absent. A plugin
    always releases; its SemVer pre-releases are working versions, never
    released, like a .devN version."""
    if new is None:
        return Verdict(NO_VERSION)
    verdict = Verdict(UNCHANGED, old, new, releases=True)
    if new == old:
        return verdict
    verdict.kind = DEV if is_semver_prerelease(new) else RELEASE
    return verdict


def is_semver_prerelease(version: str) -> bool:
    return "-" in version.split("+", 1)[0]


def is_dev(version: str) -> bool:
    return re.search(r"\.dev\d+$", version) is not None


def project_version(pyproject: dict | None) -> str | None:
    if pyproject is None:
        return None
    return pyproject.get("project", {}).get("version")


def releases_setting(pyproject: dict) -> bool | None:
    """[tool.dev-workflow] releases, or None if unset."""
    setting = pyproject.get("tool", {}).get("dev-workflow", {}).get("releases")
    if setting is not None and not isinstance(setting, bool):
        raise ValueError(
            f"[tool.dev-workflow] releases must be true or false, not {setting!r}"
        )
    return setting
