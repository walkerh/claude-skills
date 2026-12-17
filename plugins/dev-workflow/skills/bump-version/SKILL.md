---
name: bump-version
description: Commit a version bump in pyproject.toml (and uv.lock), with AI-composed release notes, as the last commit of a release PR branch. Tagging and publishing happen after the merge, with the release skill.
---

# Bump Version

Commit the version bump that a release PR carries. The bump is the last
commit on the branch; its body holds the release notes. After the PR
merges, the `release` skill tags the merge commit on main and publishes
the release from those notes.

## Purpose

The primary job of this skill is to compose meaningful release notes, then
hand off the mechanical steps to the `bump-version` script. The value is in
the AI-composed notes; the script edits `pyproject.toml`, runs `uv lock` when
git tracks a `uv.lock` (do not run it separately), and commits. It does not
tag. Fail immediately if the script exits non-zero.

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
such as a repo that versions only its tooling there. They declare it:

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

Between releases the version is a development version, `X.Y.Z.devN`,
which is never released. The `release` skill starts one right after each
release (`bump-version 0.2.1.dev0`), so commits after a release do not
carry its version; `merge-pr` refuses a PR that changes files while main's
version is still a tagged release. A `.dev` bump takes no release notes,
commits as `Start VERSION`, and may sit anywhere in a PR. If the user asks
for one directly, run `bump-version X.Y.Z.devN` and skip the steps below.

## Steps

1. Determine the target version from the invocation args (e.g.,
   `/bump-version 1.2.0`), without a leading `v`.

2. Check the branch:
   - It must not be `main`. If the user is on the standing `claude` branch,
     the `release-pr` skill renames it; do that first, or ask.
   - Run `git status`: the working tree must be clean, since the bump is a
     commit of its own.
   - Run `git fetch origin main` and `git merge-base --is-ancestor origin/main
     HEAD`. If main is not an ancestor, stop and offer to rebase onto
     `origin/main` first.

3. Gather context:
   - Read `pyproject.toml` to confirm the current version.
   - Run `git tag --sort=-version:refname` to find the most recent tag.
   - Run `git log <last-tag>..HEAD --oneline` (or all commits if no tags
     exist) to see what the release contains.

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

   Stop immediately if the script exits non-zero and surface the error to
   the user.

   `bump-version` ships in this plugin's `bin/`, which is added to `PATH` when
   the plugin is enabled. If it is not found, invoke it explicitly as
   `"${CLAUDE_PLUGIN_ROOT}/bin/bump-version"`.

6. Confirm with `git show --stat HEAD`: the subject `Bump version to VERSION`,
   the notes as the body, and `pyproject.toml` (plus `uv.lock` if tracked).

7. Tell the user the next steps: open the PR with `release-pr`, merge it with
   `merge-pr`, then run the `release` skill on main to tag and publish.
