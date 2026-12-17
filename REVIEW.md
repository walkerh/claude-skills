# Review scope

Notes for reviewers, human or automated. They keep reviews on target
and stop settled findings from coming back.

## Scope

- AUDIENCE AND PURPOSE: the dev-workflow plugin is Walker's own release
  workflow, published but explicitly encoding specific conventions.
  `plugins/dev-workflow/bin/` scripts run in users' projects under
  Python 3.8 or later; `SKILL.md` files are instructions Claude follows;
  `scripts/merge-pr` is run by the user.
- BAR: report errors that would make a release go wrong (wrong version
  written, wrong commit tagged, a merge allowed that should be refused
  or refused that should pass, a corrupted `plugin.json` or
  `pyproject.toml`), and contradictions between skills, scripts,
  `README.md`, and `CLAUDE.md`. Do not report hypothetical misuse
  outside the documented workflow.
- OUT OF SCOPE: `plugin.json` shape variants (odd indentation, key
  order, missing `version`, a location other than `.claude-plugin/`)
  beyond a clean refusal. **Why:** the plugins this serves follow the
  standard layout.
- OUT OF SCOPE: `gh` and GitHub failure modes (auth, rate limits, the
  PR head moving between check and merge, flaky CI in `land-pr`),
  except the documented PR-head check. **Why:** the user is present and
  can rerun.
- OUT OF SCOPE: releasing several things in one PR (two plugins, or a
  plugin and `pyproject.toml`) beyond a clear refusal. **Why:** the
  workflow is one version per release PR.
- OUT OF SCOPE: requests for more tests of paths that already work.
  **Why:** report an untested path only when it hides an actual error.

## Settled
