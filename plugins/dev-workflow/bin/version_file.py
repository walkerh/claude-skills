"""The version file that bump-version and release-version work on.

Either a Python project's pyproject.toml (PEP 440 versions) or a Claude
Code plugin's .claude-plugin/plugin.json (SemVer 2.0.0 versions). The
two differ in naming only:

                    pyproject.toml          plugin.json (name NAME)
    tag             vVERSION                NAME-vVERSION
    bump commit     Bump version to VERSION Bump NAME to VERSION
    start commit    Start VERSION           Start NAME VERSION
    never released  X.Y.Z.devN              any pre-release (X.Y.Z-beta.N)
    after X.Y.Z     X.Y.(Z+1).dev0          X.Y.(Z+1)-dev.0

A plugin's pre-releases are working versions, never released.

Standard library only, with no syntax newer than Python 3.8, since the
scripts run on whatever python3 is on PATH.
"""

import json
import re
from pathlib import Path

PYPROJECT = "pyproject.toml"
PLUGIN_JSON = Path(".claude-plugin") / "plugin.json"

PYPROJECT_VERSION_RE = re.compile(r'^version\s*=\s*"([^"]*)"', re.MULTILINE)
PLUGIN_VERSION_RE = re.compile(r'^(\s*"version"\s*:\s*)"([^"]*)"', re.MULTILINE)
DEV_RE = re.compile(r"\.dev\d+$")
RELEASES_FALSE_RE = re.compile(r"releases\s*=\s*false$")
# The regex recommended at https://semver.org/.
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
# A PEP 440 release, optionally with a pre-release segment: 1.2.3, 1.2.3rc1.
PEP440_RELEASE_RE = re.compile(r"(\d+(?:\.\d+)*)(?:(a|b|rc)(\d+))?")


class VersionFile:
    """A version file, named by a path relative to the repo root: the file
    itself, or a directory holding .claude-plugin/plugin.json or
    pyproject.toml."""

    def __init__(self, path=PYPROJECT):
        path = Path(path)
        if path.is_dir():
            plugin = path / PLUGIN_JSON
            path = plugin if plugin.exists() else path / PYPROJECT
        self.path = path
        self.plugin = path.name == "plugin.json"
        self.name = None
        if self.plugin and path.exists():
            self.name = json.loads(path.read_text()).get("name")

    def __str__(self):
        return str(self.path)

    # Reading and writing

    def version_in(self, text):
        """The version in TEXT, the file's contents, or None."""
        match = self._version_re().search(text)
        return match.group(match.lastindex) if match else None

    def with_version(self, text, version):
        """TEXT with its version replaced by VERSION, formatting kept."""
        if self.plugin:
            return PLUGIN_VERSION_RE.sub(rf'\g<1>"{version}"', text, count=1)
        return PYPROJECT_VERSION_RE.sub(f'version = "{version}"', text, count=1)

    def releases_disabled(self, text):
        """True if a pyproject.toml sets [tool.dev-workflow] releases =
        false. A line scan, as the python3 on PATH may predate tomllib."""
        if self.plugin:
            return False
        section = None
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if line.startswith("["):
                section = line.replace(" ", "")
            elif section == "[tool.dev-workflow]" and RELEASES_FALSE_RE.match(line):
                return True
        return False

    # Naming

    def tag(self, version):
        return f"{self.name}-v{version}" if self.plugin else f"v{version}"

    def bump_subject(self, version):
        if self.plugin:
            return f"Bump {self.name} to {version}"
        return f"Bump version to {version}"

    def start_subject(self, version):
        if self.plugin:
            return f"Start {self.name} {version}"
        return f"Start {version}"

    def bump_command(self, version):
        """The bump-version command line for VERSION."""
        if self.path == Path(PYPROJECT):
            return f"bump-version {version}"
        return f"bump-version --file {self.path} {version}"

    # Version rules

    def version_problem(self, version):
        """Why VERSION is not a valid version for this file, or None."""
        if version.startswith("v"):
            return f"give the version without the tag's v: {version[1:]}"
        if self.plugin and not SEMVER_RE.match(version):
            return f"{version} is not SemVer 2.0.0 (https://semver.org/)"
        return None

    def is_dev(self, version):
        """True for a version that is never released."""
        if self.plugin:
            match = SEMVER_RE.match(version)
            return bool(match and match.group(4))
        return bool(DEV_RE.search(version))

    def is_prerelease(self, version):
        """True for a released pre-release (PEP 440 a, b, rc)."""
        if self.plugin:
            return False
        return bool(re.search(r"(a|b|rc)\d*$", version, re.IGNORECASE))

    def next_dev_version(self, version):
        """The development version to start after releasing VERSION: the
        next patch's, or for a PEP 440 pre-release the next pre-release's
        (1.2.3rc1 -> 1.2.3rc2.dev0). None for shapes it cannot extend."""
        if self.plugin:
            match = SEMVER_RE.match(version)
            if not match or match.group(4) or match.group(5):
                return None
            major, minor, patch = match.group(1, 2, 3)
            return f"{major}.{minor}.{int(patch) + 1}-dev.0"
        match = PEP440_RELEASE_RE.fullmatch(version)
        if not match:
            return None
        release, pre, pre_n = match.groups()
        if pre:
            return f"{release}{pre}{int(pre_n) + 1}.dev0"
        parts = release.split(".")
        parts += ["0"] * (3 - len(parts))
        parts[-1] = str(int(parts[-1]) + 1)
        return ".".join(parts) + ".dev0"

    def _version_re(self):
        return PLUGIN_VERSION_RE if self.plugin else PYPROJECT_VERSION_RE
