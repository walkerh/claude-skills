"""Helpers for running the dev-workflow scripts in scratch git repos.

Every git call runs without the user's global and system config (hooks,
signing, aliases), with a fixed identity. The scripts run with PATH
limited to a scratch bin directory (git plus any stand-ins) and the
system directories.
"""

import os
import subprocess
import sys
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "bin"


def run_tool(name, repo, bin_dir, *args, stdin=""):
    """Run a script from bin/ in repo; returns the CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(BIN / name), *args],
        cwd=repo,
        env=git_env(bin_dir),
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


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


def commit_file(repo, name, text, message):
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)


def add_script(bin_dir, name, text):
    path = bin_dir / name
    path.write_text(text)
    path.chmod(0o755)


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
