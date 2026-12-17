---
name: review-fix
description: Run review-and-fix rounds on the current branch. Each round gets a fresh reviewer, the user picks findings to fix, the fixes go in as fixup commits and are autosquashed, and the scope rules in REVIEW.md grow with each finding the user rejects. Use when the user says "review and fix", "review-fix", or wants to loop on reviewing a branch until it is ready to merge.
---

# Review-Fix

Review the current branch, fix the findings the user picks, and repeat
until a round finds nothing worth fixing.

## Purpose

Fresh reviewers find something every time. Without a stated scope and
quality bar, each round goes one level deeper into corner cases. Each fix
also adds content for the next round to criticize, so the loop never
settles. Most of the useful work comes in the first round or two.

This skill counters that in three ways:

- **Scope rules.** The project records what is in and out of scope, and
  which findings are settled, in `REVIEW.md`. A one-line pointer in
  `CLAUDE.md` sends every review there, including `/code-review` and ad
  hoc sessions, without loading the rules into sessions that are not
  reviewing.
- **Learning from rejections.** Users often don't know the scope they have
  in mind until a finding crosses it. Each rejection or downgrade is
  evidence of an unstated rule. The skill turns it into a general rule and
  proposes it, instead of suppressing only that one finding.
- **A stopping rule.** When a round finds no in-scope errors, the skill
  recommends stopping.

## Scope rules

Rules live in `REVIEW.md` at the repo root, where people can read them
too. The project's `CLAUDE.md` (at the root if it exists, otherwise
`.claude/CLAUDE.md`) carries only this pointer:

```markdown
Before reviewing or critiquing content in this repo, read `REVIEW.md`.
```

Create `REVIEW.md` and the pointer if needed. If `REVIEW.md` already
holds reviewer notes in another layout, leave them in place and add new
rules beside them, in the same style. Otherwise use this layout:

```markdown
# Review scope

Notes for reviewers, human or automated. They keep reviews on target
and stop settled findings from coming back.

## Scope

- AUDIENCE AND PURPOSE: e.g. "docs/s3.md is a basic introduction for
  users who have never used S3."
- BAR: what counts as worth reporting, e.g. "Report errors a reader on
  the common path would hit. Do not report uncommon corner cases."
- OUT OF SCOPE: one bullet per excluded area, with a short **Why:**.

## Settled

- One bullet or short subsection per settled finding: a claim that was
  verified (with the evidence: version, date, experiment) or a known gap
  left on purpose (with the reason).

## Branch: BRANCH

Rules for this branch's subject only. Prune before the branch merges.

### Scope

### Settled
```

The top-level **Scope** and **Settled** sections are durable: they hold
for the repo's content after any one branch merges. A `## Branch: BRANCH`
section, named for the branch, holds rules that matter only while that
branch is under review, such as the bar for a first draft or an area the
change deliberately leaves for later. The `land-pr` skill prunes it as
the branch's last commit before the merge; step 7 catches branches
merged without it. When in doubt, put a rule under the branch: pruning
offers to promote it, while a stray durable rule is never reconsidered.

Write rules for the general case. "Intelligent-Tiering archive tiers are
out of scope beyond a one-line caveat" will catch next round's variants.
"Don't flag the `None` in it-keys.txt" catches only that one. Use
**Settled** only for specific facts and decisions that don't generalize.
Use ISO dates.

## Steps

### 0. Preconditions

- The current branch must not be `main`. A clean working tree is required.
- Find the merge base with `git merge-base main HEAD` and record the SHA.
  Every rebase in this session uses it, so the branch never moves onto a
  newer `main`. List the branch's commits with
  `git log --oneline BASE..HEAD`.
- Protect the current head with an annotated tag named `t00`, or one past
  the highest existing `tNN`, with the branch name as its message:
  `git tag -a tNN -m BRANCH`. The tag date and branch name are what
  step 7 uses to judge whether the tag is still needed. Tell the user the
  tag name.
- Protection tags are kept the way `git gc` keeps unreachable objects for
  a grace period. Delete them only through the offer in step 7.

### 1. Scope check (first round, and whenever the rules are thin)

If `CLAUDE.md` or `.claude/CLAUDE.md` has a `## Review scope` section,
the layout before dev-workflow 0.3.0, offer to migrate it first:

- Show a table of its rules, each marked **durable** (keep in the
  top-level sections), **branch** (move under `## Branch: NAME`), or
  **drop** (about content already merged and no longer under review).
  Infer the mark from what each rule is about and from
  `git log -S` on its text; the user confirms or corrects the marks.
- Write the confirmed rules into `REVIEW.md`, remove the section, and
  add the pointer. Delete `.claude/CLAUDE.md` if nothing else is left
  in it. Offer to move any other reviewer notes in the same file too.
- Commit this alone, titled `Move review scope to REVIEW.md`. It lands
  on the current branch and shows in its PR; if the user would rather
  keep it out, stop so they can migrate on a branch of its own first.

If the user declines, review with the old section as it stands.

Read `REVIEW.md`. If there are no scope rules for what this branch
changes, draft some
before reviewing. Don't ask open-ended questions. Read the diff and
propose concrete rules for the user to confirm or edit:

- **Audience and purpose**, inferred from the content. Examples: "a
  beginner's guide", "an internal script used by one team", "a library
  API".
- **Bar:** what a reviewer should report and what it should skip.
- **Likely rabbit holes:** two to four areas where a thorough reviewer
  could spend rounds that this content probably doesn't need. For example:
  rare variants of a service, robustness of example shell code, exhaustive
  option coverage, portability to platforms nobody uses. Ask whether each
  one is in or out.

The rabbit-hole list matters most. It brings out limits the user holds
but hasn't stated. Keep the proposal short. When the user answers, write
the rules (see step 5 for how to commit them).

### 2. Review in a fresh subagent

Start a `general-purpose` Agent so the reviewer is not influenced by
earlier rounds or by this session's view of the code. Its prompt must:

- Name the branch and say to review `git diff BASE..HEAD`. Commits that
  are already on `main` are not under review.
- Say to read and obey `REVIEW.md`: the top-level sections and the
  `## Branch:` section for this branch, ignoring other branches'
  sections. Don't report anything that is out of scope or settled.
  `REVIEW.md` may appear in the diff; it is instructions to the
  reviewer, not content under review.
- Ask for each finding:
  - file:line and a one-sentence statement of the problem;
  - **class**, exactly one of these three:
    - `error`: wrong or broken on an in-scope path, including anything
      that breaks a requirement stated in `REVIEW.md`;
    - `gap`: something in scope is missing or unclear;
    - `polish`: wording or style;
  - **confidence**: `verified` (checked against code, source, or a
    command it ran) or `from memory`;
  - **fix size**: `local` (a word, a line, a caveat) or `expands` (adds a
    section, script, or example), with the smallest fix it suggests.
- Say not to edit files and not to commit.
- Ask it to also list what it checked and found correct, briefly.

### 3. Present the round

Number the findings with errors first. Show class, confidence, and fix
size on each line. Then:

- **Clusters.** If two or more findings share a topic (one service
  feature, one script, one kind of edge case), say so. Ask whether that
  topic belongs in scope at all. A cluster usually means a rabbit hole
  the scope rules missed.
- **Expanding fixes.** For each `expands` finding, offer a smaller
  alternative: a caveat, a link to upstream docs, or a statement that the
  topic is not covered. Recommend the smaller alternative. An expanding
  fix adds new content, and the next round tends to find its errors.
- **Stopping.** If there are no `error` findings, say the branch looks
  ready and recommend stopping. If every remaining error is `local`,
  recommend fixing those and stopping without another round. Fixing gaps
  and polish is still the user's choice. From round 3 on, give the count
  of findings per round so far, so the user can see whether the loop is
  converging.

Then wait. Typical replies: "fix 1, 3", "2 caveat only", "4 out of scope",
"all".

### 4. Turn rejections into rules

For each finding the user rejects, downgrades (for example "caveat
only"), or answers with a reason ("this is a basic intro"), propose one
rule. Base it on the reason, not the finding. Show the proposed rules as
a short list and say where each would go: **Scope** or **Settled**, and
durable or under this branch's section. Add
the ones the user approves. Don't ask to add a rule that duplicates one
already there; tighten the existing rule instead.

If the user verified a disputed claim, for example by running an
experiment, record it under **Settled** with the evidence.

Findings the user neither picks nor rejects are left alone: not fixed,
and not turned into rules, since there is no reason to base a rule on.
If any of them is on an in-scope main path, say so and ask about those
before moving on.

### 5. Fix

Work through the chosen findings one at a time:

- Make the smallest fix that resolves the finding, unless the user asked
  for more. Don't add new sections, scripts, or examples unless the user
  chose that.
- Commit each finding separately. If branch commits touched the lines
  being fixed, use `git commit --fixup=SHA` with the newest branch commit
  that touched those lines or the few lines around them. A fixup to an
  older commit conflicts during autosquash when a later commit rewrote
  the neighbouring lines. If no branch commit touched them, make a normal
  commit with its own message.
- If more than one branch commit touched those lines, the user chooses
  the target. Show a table of the candidate commits with their subjects
  and the number of fixed lines each touched, and offer "a normal
  commit" as an option. Suggest the newest as the default; it is only a
  heuristic.
- Commit scope-rule changes separately from the fixes. Use a fixup to the
  branch's existing scope-rule commit if there is one. Otherwise make a
  new commit titled `Narrow review scope: TOPIC`, with the user's reason
  in the body.
- Then run `git rebase --autosquash BASE` (non-interactive; needs Git
  2.44 or later). If it stops on a conflict, run `git rebase --abort` so
  the branch is back to the committed, unsquashed fixups. Report the
  conflict and propose retargeting the conflicting fixups to a newer
  commit. Don't resolve conflicts by guessing.
- Run the project's checks (pre-commit, tests, linters) on what changed.
  If they fail, report the failure and stop. The protection tag from
  step 0 holds the pre-session head.

Report the new `git log --oneline BASE..HEAD`.

### 6. Next round

Ask whether to run another round. If yes, go back to step 2. The new
reviewer is a fresh subagent and reads the updated scope rules from disk,
so there is no need to `/clear`. If `REVIEW.md` changed a lot, re-read
it before starting the round.

When the user is done, list:

- the protection tag created this session;
- the scope rules added during the session, durable and branch
  separately;
- branch commits whose message no longer describes what the fixups made
  of them. Offer to update those messages.

If the branch has branch rules, mention that `land-pr` prunes them
and merges, once the PR has had its last review.

### 7. Cleanup

#### Branch rules

`land-pr` prunes a branch's own section before it merges. This step
catches sections left by branches merged without it.

For each `## Branch: NAME` section in `REVIEW.md` other than the current
branch's, check whether NAME is obsolete by the same test as tags below.
For each obsolete section, show its rules and offer, rule by rule, to
drop it or promote it to the durable sections. Rules that still hold for
the merged content are worth promoting; most are not. Apply only what
the user confirms, and commit it alone, titled
`Prune review scope: NAME`.

#### Tags

List all `tNN` tags with `git for-each-ref refs/tags/t[0-9]*`. A tag is
**obsolete** if its branch (the tag message) has a merged PR
(`gh pr list --state merged --head BRANCH`) or no longer exists locally
or on `origin`. A tag is **old** if its tag date is more than 30 days
ago. Lightweight tags from before this skill used annotated ones have no
branch or tag date: use the tagged commit's committer date for age, and
don't judge them obsolete.

If there are more than 10 tags, or any tag is obsolete or old, offer
cleanup:

- Show a table of the obsolete and old tags: name, date, branch, and
  reason. Offer to delete only those. The user may pick a subset. Never
  offer the tag created this session.
- If the trigger was the count alone and nothing is obsolete or old, say
  so and skip to renumbering.
- Then, if the remaining tags have gaps in their numbering, offer to
  renumber them to `t00`, `t01`, ... in date order. Work upward from
  the lowest number, so each new name is already free. Recreate each one as an annotated tag on the same commit
  with the same message, setting `GIT_COMMITTER_DATE` to the original
  tag date so its age is kept, then delete the old name. Lightweight
  tags are renamed as lightweight tags.

If nothing is obsolete or old and there are no gaps, there is nothing to
offer, whatever the count. Say nothing about cleanup.
