---
name: bump-version
description: Commit a version bump in pyproject.toml (and uv.lock) or a Claude Code plugin's plugin.json, with AI-composed release notes, as the last commit of a release PR branch. Tagging and publishing happen after the merge, with the release skill.
---

# Bump Version

Commit the version bump that a release PR carries. The bump is the last
commit on the branch; its body holds the release notes. After the PR
merges, the `release` skill tags the merge commit on main and publishes
the release from those notes.

## Purpose

The primary job of this skill is to compose meaningful release notes, then
hand off the mechanical steps to the `bump-version` script. The value is in
the AI-composed notes; the script edits the version file, runs `uv lock` when
it is `pyproject.toml` and git tracks a `uv.lock` (do not run it
separately), and commits. It does not tag. Fail immediately if the script
exits non-zero.

## Version files

The script's `--file PATH` names the version file, relative to the repo
root: `pyproject.toml` (the default), a Claude Code plugin's
`.claude-plugin/plugin.json`, or the plugin's directory. They differ in
naming:

| | `pyproject.toml` | plugin `NAME` |
|---|---|---|
| Versions | PEP 440 | SemVer 2.0.0 |
| Bump commit | `Bump version to VERSION` | `Bump NAME to VERSION` |
| Tag | `vVERSION` | `NAME-vVERSION` |
| Never released | `X.Y.Z.devN` | any pre-release (`-beta.N`, `-dev.N`) |

One version file per release PR: a version must name one tree, and only
one bump can be the last commit. A repo with several plugins releases
each in its own PR.

## The release-PR shape

A version must name exactly one tree. The bump commit and the merge commit
both hold the new version, so they must hold the same files:

- The bump is the **last** commit on the PR branch. Anything that lands
  after it, even a typo fix, means bumping again or reordering.
- The branch is **level with main** (main is an ancestor of it), so the
  merge commit changes nothing. If main has moved, rebase onto it before
  bumping, or rebase and redo the bump.
- The PR merges with a **merge commit** (`merge-pr` does), never a squash
  or rebase.

`merge-pr` refuses to merge a version-bump PR that breaks these rules, and
`release-version` checks the tree again before tagging.

## Projects that do not release

Some projects keep a version in `pyproject.toml` that is never released,
such as a repo that versions only its tooling there (and may release
plugins from `plugin.json` instead). They declare it:

```toml
[tool.dev-workflow]
releases = false
```

The `bump-version` script then refuses; such a version is edited by hand.
`merge-pr` merges a PR that changes it as an ordinary PR. Without the
setting, `merge-pr` treats a version change as a release only on
evidence: a `[build-system]` table, `v*` tags on origin, or a bump commit
at the PR's head. Otherwise it warns and merges.

## Development versions

Between releases the version is a development version, `X.Y.Z.devN`
(for a plugin, a SemVer pre-release such as `X.Y.Z-beta.N` or
`X.Y.Z-dev.N`), which is never released. The `release` skill names one to
start right after each release (`bump-version 0.2.1.dev0`, or
`bump-version --file plugins/NAME 0.2.1-dev.0`), so commits after a
release do not carry its version; `merge-pr` refuses a PR that changes
files under a version that is still a tagged release. A development bump
takes no release notes, commits as `Start VERSION` (`Start NAME VERSION`),
and may sit anywhere in a PR. If the user asks for one directly, run the
script with that version and skip the steps below.

## Steps

1. Determine the target version from the invocation args (e.g.,
   `/bump-version 1.2.0`), without a leading `v`, and the version file.
   If the repo has `.claude-plugin/plugin.json` files and the user did not
   name one, ask which plugin, or whether it is `pyproject.toml`.

2. Check the branch:
   - It must not be `main`. If the user is on the standing `claude` branch,
     the `release-pr` skill renames it; do that first, or ask.
   - Run `git status`: the working tree must be clean, since the bump is a
     commit of its own.
   - Run `git fetch origin main` and `git merge-base --is-ancestor origin/main
     HEAD`. If main is not an ancestor, stop and offer to rebase onto
     `origin/main` first.

3. Gather context:
   - Read the version file to confirm the current version.
   - Find the most recent release tag for it:
     `git tag --list 'v*' --sort=-version:refname`, or `'NAME-v*'` for a
     plugin.
   - Run `git log <last-tag>..HEAD --oneline` (or all commits if no tags
     exist) to see what the release contains. For a plugin, add
     `-- PLUGIN_DIR` to see only its commits.

4. Compose the release notes:
   - The first line is the release title, e.g. `fsbrowse 0.2.0: the filter`.
     It becomes the GitHub Release title.
   - Then a blank line and the body: what changed, usually as bullets.
   - Wrap at 72 columns: the notes are a commit body, so commit-msg hooks
     such as gitlint apply.
   - If the user has provided points, build on them. Otherwise derive the
     notes from the commits and ask the user to confirm or amend before
     proceeding.
   - Keep the tone factual and concise — no marketing language.

5. Pipe the notes to the script via stdin using a Bash heredoc:

   ```bash
   bump-version VERSION <<'EOF'
   <composed notes>
   EOF
   ```

   For a plugin, add `--file PLUGIN_DIR` before `VERSION`.

   Stop immediately if the script exits non-zero and surface the error to
   the user.

   `bump-version` ships in this plugin's `bin/`, which is added to `PATH` when
   the plugin is enabled. If it is not found, invoke it explicitly as
   `"${CLAUDE_PLUGIN_ROOT}/bin/bump-version"`.

6. Confirm with `git show --stat HEAD`: the subject `Bump version to VERSION`
   (`Bump NAME to VERSION`), the notes as the body, and the version file
   (plus `uv.lock` if tracked).

7. Tell the user the next steps: open the PR with `release-pr`, merge it with
   `merge-pr`, then run the `release` skill on main to tag and publish.
