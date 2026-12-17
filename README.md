# claude-skills

A [Claude Code](https://claude.com/claude-code) plugin marketplace holding two
small plugins: a git release workflow, and project note-keeping.

## Install

```text
/plugin marketplace add walkerh/claude-skills
/plugin install dev-workflow@hale-skills
/plugin install project-notes@hale-skills
```

Install either one on its own — they share nothing. Skills are namespaced as
`/dev-workflow:release-pr`, `/project-notes:transcript`, and so on; the short
form works when no other skill claims the name.

## Plugins

### `dev-workflow`

| Skill | What it does |
|---|---|
| `bump-version` | Composes release notes from recent commits, then commits the version bump in `pyproject.toml` (and `uv.lock`) or a plugin's `plugin.json` with the notes as its body, as the last commit of a release PR. Does not tag. |
| `release-pr` | Generates the PR title, body, and merge commit message for the current branch, pushes, and opens the PR. For a release PR, first checks that the bump is the last commit and the branch is level with main. |
| `land-pr` | User-invoked only. Prunes the branch's rules from `REVIEW.md` as its last commit (keeping a release PR's bump last), pushes, waits for CI, runs `merge-pr`, then offers to delete the branch's protection tags and fast-forward `claude`. |
| `release` | After the release PR merges: checks that the version names a single tree and the lockfile is current, tags the merge commit on main with the notes, pushes the tag, and creates the GitHub Release. |
| `review-fix` | Loops review rounds on the current branch, each by a fresh reviewer; fixes chosen findings as autosquashed fixups and turns rejected findings into scope rules in `REVIEW.md`, pruning rules left by branches merged without `land-pr`. |
| `validate-worktree` | Checks that the current environment meets Claude worktree requirements. |

**These encode a specific set of conventions.** They will not fit your workflow
unedited unless you share them:

- **A standing local-only `claude` branch.** Work happens there rather than on a
  named branch; `release-pr` renames it to something descriptive when it is time
  to open a PR. If you branch normally, `release-pr` skips that step and the
  rest still applies.
- **A gitignored `local/` directory.** `release-pr` writes the proposed merge
  commit message to `local/merge.txt` so it can be reviewed and hand-edited
  before being pasted into the merge dialog. Without a `local/` directory that
  git ignores, it will write an untracked file into your repo root.
- **`PR #{id} {branch-name}` as the merge commit title.** The bare branch name,
  no owner prefix.
- **`pyproject.toml` or `plugin.json` as the version source.**
  `bump-version` and `release` work on a Python project's `pyproject.toml`
  or, with `--file`, a Claude Code plugin's `.claude-plugin/plugin.json`
  (SemVer; tags `NAME-vVERSION`; pre-releases are working versions, never
  released). One version per release PR. A project whose `pyproject.toml`
  version is never released (this repo's names its Python tooling) sets
  `[tool.dev-workflow] releases = false`: the release scripts then refuse,
  and `merge-pr` merges a version change as an ordinary PR. Without the
  setting, `merge-pr` treats a version change as a release only given a
  `[build-system]` table, `v*` tags on origin, or a bump commit at the
  PR's head; otherwise it warns and merges.
- **Releases go through a PR, and the tag goes on main.** `bump-version`
  commits the bump as the last commit of a branch level with main; the PR
  merges with a merge commit (`scripts/merge-pr` refuses any other shape);
  then `release` tags the merge commit. A version names
  exactly one tree: the bump commit and the merge commit share both, and
  `release` refuses otherwise. The release notes live in the bump commit's
  body and become the tag message and the GitHub Release. Right after a
  release, the work branch starts a development version (`X.Y.Z.devN`, or
  a plugin pre-release), so no later commit carries the released version;
  `merge-pr` refuses a PR that changes files (for a plugin, files in its
  directory) without one.
- **Fixup commits, autosquashed.** `review-fix` folds each fix into the branch
  commit it corrects, using `git rebase --autosquash` (Git 2.44 or later).
  Before each session it tags the current head `tNN` so the original can be
  recovered. The tags are kept, as `git gc` keeps unreachable objects for a
  while. At the end of a session it offers to delete tags older than 30 days
  or whose branch has merged, and to renumber the rest.
- **`main` as the base branch**, and the `gh` CLI installed and authenticated.

`bin/` holds the scripts the skills shell out to (`bump-version`,
`release-version`, `validate_worktree.sh`) and is added to `PATH` when the
plugin is enabled.

`scripts/` holds scripts you run yourself, deliberately kept off Claude's
`PATH`. `merge-pr` merges the current branch's PR with the subject and body
from `local/merge.txt`, checks that GitHub's PR head is the local `HEAD`
and that a release PR has the shape above, and cleans up the branch. It is
a `uv run` script; symlink it from a directory on your `PATH`. The
`land-pr` skill runs it too, but only when you invoke that skill.

### `project-notes`

| Skill | What it does |
|---|---|
| `micro-project` | Scaffolds and maintains a lightweight per-project wiki — what is known, what is open, what needs doing. |
| `transcript` | Converts a `.vtt`, `.docx`, or `.txt` transcript into clean speaker-attributed text, then reads it faithfully. |

These two ship together because `micro-project` is a natural consumer of
`transcript`: a recording distilled into project notes is the common case. They
carry no assumptions about your git setup.

`transcript`'s `scripts/transcript_to_text.py` is **standard library only**, with
a plain `#!/usr/bin/env python3` shebang. That is deliberate — it has to run in
sandboxes with no `uv` and no Homebrew Python, including claude.ai's. Please keep
it dependency-free.

The `transcript` skill description mentions a `meeting-minutes` skill, which
lives in a private repo and is not part of this marketplace. The reference is
harmless — it only steers away from this skill in a workflow you will not have.

## Developing

```bash
claude plugin validate ./plugins/dev-workflow --strict
claude plugin validate ./plugins/project-notes --strict
uv run pytest
uv run ruff check
uv run ruff format --check
```

To try changes before pushing, load the working tree for a single session:

```bash
claude --plugin-dir ./plugins
```

`--plugin-dir` takes a plugin directory, or a folder of them as here, and
loads it for that session only; nothing is written to settings. If the same
plugin is also installed from the marketplace, the local copy replaces it for
that session, so there is nothing to disable first. Point at one plugin, such
as `./plugins/dev-workflow`, to load just that one.

Skills installed from a personal directory (`~/.claude/skills/`) take precedence
over plugin skills of the same name, so a draft copy left lying around will
silently shadow the installed version.

## License

MIT
