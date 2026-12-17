---
name: release
description: Tag and publish a release after its version-bump PR has merged - checks that the version names a single tree and the lockfile is current, tags the merge commit on main, pushes the tag, and creates the GitHub Release. Use when the user says "release", "tag the release", or "publish VERSION" after merging a bump PR.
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
branch moves to a development version (`X.Y.Z.devN`, never released), so
no later commit carries the released version either.

A project whose `pyproject.toml` sets `[tool.dev-workflow] releases =
false` does not release from it, and `release-version` refuses to run.

## Steps

1. Make sure the user is on `main`, up to date (`git switch main`,
   `git pull --ff-only`), with a clean working tree.

2. Run the checks and show the plan:

   ```bash
   release-version --dry-run
   ```

   It finds the commit that set the version (subject `Bump version to
   VERSION`), checks that every commit from it to HEAD has HEAD's tree,
   checks a tracked `uv.lock` with `uv lock --check`, and lists the steps
   still to do: create the annotated tag `vVERSION` on HEAD, push it, and,
   when origin is on GitHub, create the GitHub Release (marked pre-release
   for a, b, rc, and dev versions).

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

5. Confirm with `git describe main` (it prints just `vVERSION`) and, for a
   GitHub repo, `gh release view vVERSION`. Give the user the release URL.

6. Start the next development version, so commits after the release do
   not carry its version (`merge-pr` refuses a PR that changes files while
   main's version is still a tagged release):
   - Switch to the work branch: the standing `claude` branch if the repo
     has one (fast-forward it to main first), otherwise ask which branch.
   - Run the command `release-version` printed, e.g.
     `bump-version 0.2.1.dev0`. A `.dev` version takes no notes; the
     commit is `Start 0.2.1.dev0`.
   - Leave it unpushed: it goes out with the next PR.
