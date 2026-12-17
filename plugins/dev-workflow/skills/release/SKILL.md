---
name: release
description: Tag and publish a release (of a Python project or a Claude Code plugin) after its version-bump PR has merged - checks that the version names a single tree and the lockfile is current, tags the merge commit on main, pushes the tag, and creates the GitHub Release. Use when the user says "release", "tag the release", or "publish VERSION" after merging a bump PR.
---

# Release

Publish the version that a merged release PR set. This is the explicit last
step of the release workflow:

1. `bump-version` commits the bump, with the release notes, as the last
   commit of a PR branch.
2. `release-pr` opens the PR; `merge-pr` merges it with a merge commit.
3. **This skill** tags that merge commit on main and publishes the release.

The tag goes on main, so `git describe main` names the release exactly. The
bump commit and the merge commit share one version, and the script refuses
unless they also share one tree. Afterwards the first commit on the work
branch moves to a development version (`X.Y.Z.devN`, or a plugin's
SemVer pre-release; never released), so no later commit carries the
released version either.

The version file is `pyproject.toml` or a Claude Code plugin's
`.claude-plugin/plugin.json`; see "Version files" in the `bump-version`
skill. A plugin's tag is `NAME-vVERSION`. A project whose
`pyproject.toml` sets `[tool.dev-workflow] releases = false` does not
release from it, and `release-version` refuses to run on it.

## Steps

1. Make sure the user is on `main`, up to date (`git switch main`,
   `git pull --ff-only`), with a clean working tree. Find which version
   file the merged PR bumped: the merge commit's second parent is the
   bump (`git log -1 --format=%s HEAD^2`), `Bump version to VERSION` for
   `pyproject.toml` or `Bump NAME to VERSION` for plugin `NAME`.

2. Run the checks and show the plan:

   ```bash
   release-version --dry-run
   ```

   For a plugin, add `--file PLUGIN_DIR` (here and in step 4).

   It finds the commit that set the version (the bump subject above),
   checks that every commit from it to HEAD has HEAD's tree, checks a
   tracked `uv.lock` with `uv lock --check` (`pyproject.toml` only), and
   lists the steps still to do: create the annotated tag on HEAD, push
   it, and, when origin is on GitHub, create the GitHub Release (marked
   pre-release for PEP 440 a, b, and rc versions).

   If it fails, stop and explain. A failed single-tree check cannot be
   fixed in place: the merged version names two trees, so the remedy is a
   new bump PR to the next version. Never move or recreate an existing tag
   without the user's explicit instruction.

3. Show the user the version, the release notes (`git log -1 --format=%B`
   on the bump commit the dry run named), and the planned steps. Tagging
   and publishing are outward-facing, so get an explicit go-ahead.

4. Run it:

   ```bash
   release-version
   ```

   If it fails partway (say, the GitHub Release could not be created after
   the tag was pushed), fix the cause and run it again: finished steps are
   skipped.

   `release-version` ships in this plugin's `bin/`, which is added to `PATH`
   when the plugin is enabled. If it is not found, invoke it explicitly as
   `"${CLAUDE_PLUGIN_ROOT}/bin/release-version"`.

5. Confirm with `git describe --match 'TAG_PREFIX*' main`, where the
   prefix is `v` or `NAME-v` (it prints just the tag), and, for a GitHub
   repo, `gh release view TAG`. Give the user the release URL.

6. Start the next development version, so commits after the release do
   not carry its version (`merge-pr` refuses a PR that changes files under
   a version that is still a tagged release):
   - Switch to the work branch: the standing `claude` branch if the repo
     has one (fast-forward it to main first), otherwise ask which branch.
   - Run the command `release-version` printed, e.g.
     `bump-version 0.2.1.dev0` or
     `bump-version --file plugins/NAME/.claude-plugin/plugin.json 0.2.1-dev.0`.
     A development version takes no notes; the commit is `Start VERSION`
     (`Start NAME VERSION`). If the project's conventions call for a
     different working version (say, the next `-beta.1`), use that.
   - Leave it unpushed: it goes out with the next PR.
