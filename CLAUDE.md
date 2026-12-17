# CLAUDE.md

Before reviewing or critiquing content in this repo, read `REVIEW.md`.

## Versions

The repo has three independently versioned components:

| Component | Version source |
|---|---|
| dev-workflow plugin | `plugins/dev-workflow/.claude-plugin/plugin.json` |
| project-notes plugin | `plugins/project-notes/.claude-plugin/plugin.json` |
| Python tooling (pytest, ruff, their config) | `pyproject.toml` |

### Plugins

- Plugin versions follow [SemVer 2.0.0](https://semver.org/) strictly.
  Pre-release identifiers are dot-separated, with the number as its own
  identifier (`-beta.1`, `-dev.0`, not `-beta1`), so `beta.10` sorts
  after `beta.2`. Python's `.devN` and `b1` forms belong only in
  `pyproject.toml`. A pre-commit hook (`scripts/check_plugin_semver.py`)
  enforces both rules.
- A release version (no pre-release suffix, e.g. `0.2.0`) names exactly
  one tree: the bump commit that sets it, and the PR's merge commit,
  which holds the same files.
- The first commit after a release must bump the plugin's version to the
  next pre-release, chosen by the change: patch for a fix, minor for a
  feature, major for a breaking change (e.g. `0.2.0` → `0.3.0-beta.1`
  for a feature). While the major version is 0, a breaking change bumps
  the minor version. Later commits before the next release keep that
  version, or raise it if a bigger change lands.
- A development version (`X.Y.Z-dev.N`, e.g. `0.2.1-dev.0`) also counts
  as a pre-release. Use it when the change is not yet known: start at
  the next patch, and replace it with a `-beta.N` or release version
  once the change is chosen.
- Release a plugin with the plugin's own workflow, one plugin per
  release PR: `bump-version --file plugins/NAME VERSION` as the PR's last
  commit (`Bump NAME to VERSION`, notes in the body), `release-pr`,
  `merge-pr` (or `land-pr`), then `release-version --file plugins/NAME`
  on main.
- Release tags are annotated and named with the plugin name, `-v`, and
  the version, e.g. `dev-workflow-v0.3.0`, on the PR's merge commit on
  main. (`dev-workflow-v0.2.0`, from before this rule, is on its bump
  commit.)

### Python tooling

- The version names the contents of `pyproject.toml` and `uv.lock`, so
  it stays the same across every commit that leaves them alone.
- No pre-releases. Any commit that changes the tooling (dependencies,
  tool configuration, or the lockfile) bumps the version in that same
  commit, usually the patch number (`0.1.1` → `0.1.2`).
- Not tagged. `[tool.dev-workflow] releases = false` says so, so
  `bump-version` and `release-version` refuse here and `merge-pr`
  merges a tooling bump as an ordinary PR. Bump it by hand.
- After changing `pyproject.toml`, run `uv lock` and commit `uv.lock`
  with it.

## Hooks

pre-commit runs every check (Markdown, JSON, commit messages, ruff,
plugin versions) from `.venv`. In each clone or worktree, after
`uv sync`:

```bash
.venv/bin/pre-commit install --hook-type pre-commit --hook-type commit-msg
```
