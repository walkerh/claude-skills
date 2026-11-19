# Notes

Findings that are out of scope for the work that surfaced them, kept here so
they are not lost. Each entry states what was found, why it was deferred, and
what resolving it would involve.

## Plugin eval suites

`claude plugin eval` would be worth adding for the skills with enough real usage
to have regressions worth catching. As of 2026-10, `release-pr` had 14
invocations and `micro-project` 11.

Deferred because every eval case is a real model call. Needs a `--max-cost-usd`
budget and a decision about whether it runs in CI or on demand before it is
worth building. Note that `claude plugin validate` is schema-only and does not
cover behaviour.
