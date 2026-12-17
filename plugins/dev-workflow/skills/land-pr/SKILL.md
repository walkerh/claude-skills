---
name: land-pr
description: Finish the current branch's PR - prune its review rules from REVIEW.md, redo the version bump if it is a release PR, push, wait for CI, merge with merge-pr, then clean up tags and the claude branch. Use when the user says "land the PR", "land-pr", or "prune and merge".
disable-model-invocation: true
---

# Land PR

Merge the current branch's open PR, after removing the review rules
that only applied to it.

## Purpose

`review-fix` writes rules for one branch under `## Branch: BRANCH` in
`REVIEW.md`. They steer reviews while the branch is open and are noise
once it merges. This skill prunes them as the branch's last commit
before the merge, so `main` never carries them, and each rule gets its
promote-or-drop decision while the review is fresh. It runs after the
last review, including any review on the PR itself, which is why the
prune is not part of `release-pr`.

The user typing this command is the approval to push and to merge. Do
not run it on your own initiative, and do not merge any other way.

## Steps

### 0. Preconditions

- The current branch is not `main` or `claude`, and the working tree is
  clean.
- The branch has an open PR: `gh pr view --json number,state,headRefOid`.
  If there is none, stop and suggest `release-pr`.
- `local/merge.txt` exists (`merge-pr` reads it). If not, stop and
  suggest `release-pr`, which writes it.
- Note whether this is a release PR: a branch commit
  (`git log --format='%h %s' origin/main..HEAD`) has the subject
  `Bump version to VERSION`, or `Bump NAME to VERSION` for a plugin.
  Note the newest such commit as BUMP. It need not be the head:
  `review-fix` can commit after it.

### 1. Prune the branch rules

Find `## Branch: BRANCH` for the current branch in `REVIEW.md`. If
there is no such section, or no `REVIEW.md`, skip to step 2.

Show its rules and ask, rule by rule, whether to **promote** each to
the durable **Scope** or **Settled** sections or **drop** it. Recommend
one for each: a rule promotes if it still holds for the merged content
on `main`, and most branch rules do not. Apply the answers, remove the
section, and commit it alone, titled `Prune review scope: BRANCH`. If
any rules were promoted, list them in the body.

### 2. Keep the bump last (release PRs only)

`merge-pr` requires a release PR's head to be its bump commit, so
commits after BUMP (the prune from step 1, or `review-fix` commits)
have to go under it. If BUMP is not `HEAD` on a release PR:

1. Save the bump's notes: `git log -1 --format=%b BUMP` to
   `local/release-notes.txt`. Its first line is the release title.
2. Move the later commits below the bump:
   `git rebase --onto BUMP^ BUMP` replays them onto the bump's parent,
   dropping the bump. If it conflicts, `git rebase --abort` and stop.
3. Redo the bump with the same notes, as the `bump-version` skill
   describes: `bump-version VERSION local/release-notes.txt`, with
   `--file PLUGIN_DIR` before `VERSION` for a plugin. Its checks (clean
   tree, level with `origin/main`) apply.

The old bump commit stays in the reflog. Delete `local/release-notes.txt`
once the bump is committed.

### 3. Push

Push the branch. A rewritten history (step 2) needs
`git push --force-with-lease`. Permission rules often deny force
pushes, so ask the user to run that one themselves (`! git push
--force-with-lease`) rather than trying it.

If the push fails or is blocked, stop. `merge-pr` would refuse anyway,
since GitHub's PR head would not be the local `HEAD`.

### 4. Wait for CI

Run `gh pr checks --watch` on the new head. If the PR has no checks
(`no checks reported`), go on. If any check fails, stop and report it.

### 5. Update the merge message

Read `local/merge.txt`. If step 1 promoted rules, offer a bullet for
them, such as "- Keep the review rule on X". A rule that was only
dropped needs no bullet: it was added and removed on the same branch,
so the merge changes nothing there. Leave the subject line alone.

### 6. Merge

Run `merge-pr`. It is a `uv run` script in this plugin's `scripts/`,
not on `PATH` through the plugin: use `merge-pr` if the user has it on
`PATH`, otherwise `"${CLAUDE_PLUGIN_ROOT}/scripts/merge-pr"`. Pass no
options unless the user asked for them.

If it exits non-zero, report its output and stop. Do not retry with
`--skip-check` or merge with `gh` directly.

`merge-pr` leaves the repo on an updated `main` with the branch
deleted. For a release PR, tell the user the next step is the `release`
skill on `main`.

### 7. Clean up

- **Protection tags.** List this branch's `tNN` tags:
  `git for-each-ref refs/tags/t[0-9]* --format='%(refname:short) %(contents:subject)'`,
  keeping those whose message is the branch name. The branch is merged,
  so they are obsolete by `review-fix`'s own test. Offer to delete them.
- **The `claude` branch.** If a local `claude` branch exists and is
  behind `main`, offer to fast-forward it: `git switch claude`, then
  `git merge --ff-only main`. If it has commits `main` lacks, report
  that and leave it.
