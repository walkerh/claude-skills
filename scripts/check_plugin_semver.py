"""Check that plugin.json versions are strict SemVer 2.0.0.

Usage: check_plugin_semver.py PLUGIN_JSON...

Beyond SemVer, enforce this repo's rule that a pre-release number is
its own identifier (`-beta.1`, not `-beta1`), so pre-releases sort
numerically. Exits 1 and names each bad file if any check fails.
"""

import json
import re
import sys
from pathlib import Path

# The regex recommended at https://semver.org/, with named groups.
SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<buildmetadata>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
# A pre-release identifier with letters followed by a number: beta1.
FUSED_NUMBER_RE = re.compile(r"[a-zA-Z-]\d+$")


def main(argv):
    errors = [error for path in argv for error in check_file(Path(path))]
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


def check_file(path):
    try:
        version = json.loads(path.read_text()).get("version")
    except (OSError, ValueError) as exc:
        return [f"{path}: cannot read: {exc}"]
    if version is None:
        return [f"{path}: no version field"]
    problem = version_problem(version)
    return [f"{path}: version {version!r}: {problem}"] if problem else []


def version_problem(version):
    """Why VERSION breaks the rules, or None if it is fine."""
    match = SEMVER_RE.match(version)
    if not match:
        return "not SemVer 2.0.0 (https://semver.org/)"
    for identifier in (match["prerelease"] or "").split("."):
        if FUSED_NUMBER_RE.search(identifier):
            return f"write {identifier!r} with a dot before its number, e.g. beta.1"
    return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
