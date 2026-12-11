# CLAUDE.md

## Versions

The repo has three independently versioned components:

| Component | Version source |
|---|---|
| dev-workflow plugin | `plugins/dev-workflow/.claude-plugin/plugin.json` |
| project-notes plugin | `plugins/project-notes/.claude-plugin/plugin.json` |
| Python tooling (pytest, ruff, their config) | `pyproject.toml` |

### Plugins

- A release version (no pre-release suffix, e.g. `0.2.0`) appears in
  exactly one commit: the one that sets it.
- The first commit after a release must bump the plugin's version to the
  next pre-release, chosen by the change: patch for a fix, minor for a
  feature, major for a breaking change (e.g. `0.2.0` → `0.3.0-beta1` for
  a feature). Later commits before the next release keep that version,
  or raise it if a bigger change lands.
- A development version (`X.Y.Z.devN`, e.g. `0.2.1.dev0`) also counts
  as a pre-release. Use it when the change is not yet known: start at
  the next patch, and replace it with a `-betaN` or release version
  once the change is chosen.
- Release tags are annotated and named with the plugin name, `-v`, and
  the version, e.g. `dev-workflow-v0.2.0`, on the commit that sets the
  release version. A commit that releases both plugins gets one tag for
  each.

### Python tooling

- The version names the contents of `pyproject.toml` and `uv.lock`, so
  it stays the same across every commit that leaves them alone.
- No pre-releases. Any commit that changes the tooling (dependencies,
  tool configuration, or the lockfile) bumps the version in that same
  commit, usually the patch number (`0.1.1` → `0.1.2`).
- Not tagged.
- After changing `pyproject.toml`, run `uv lock` and commit `uv.lock`
  with it.
