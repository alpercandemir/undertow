# Session 14 · One GitHub Actions review

> **Transition note · 2026-12-15** — This is the current read-only baseline. [Sessions 20](20-review-decision.md) and [21](21-test-commit.md) will replace eager export and manual download with an explicit selection and guarded commit.

Use [configuration](../adr/0003-project-configuration.md), [verification](../adr/0006-adapter-frames.md),
[native tests](../adr/0007-native-test-runner.md) and [saved review identity](../adr/0009-installed-review.md).
Keep replay, proofs, historical examples and pilot inputs unchanged.

## Acceptance

- [x] Call one reusable read-only job on trusted internal PRs. Preserve the target scenario, merge base, exact head and diagnostics.
- [x] Verify both alternatives for Python and JS/TS findings in Actions. Leave the decision to the reviewer. Show gaps and keep command and HTTP reports.
- [x] Document one PR path and prepare release notes without publishing.

## Handoff

2026-12-15 · Started at `8cee5f5` with Session 13 changes to the README, guides,
roadmap, example and installed tests. They landed as `6400abe` before editing.

The local diff adds [the reusable job](../../.github/workflows/undertow.yml),
[its caller](../examples/undertow-pr.yml), [installed checks](../../tests/installed_cli.py),
[ADR 0011](../adr/0011-actions-review.md) and [draft prerelease notes](../release-notes.md).
The README, team and PR guides now follow one PR. Contributor and adapter links
lead to the moved demo. The engine and older manual Action are unchanged.

The first check found inline steps instead of a reusable call. After extraction
the existing three PR checks passed. A second check found no verification step.
The job now saves evidence before processing each full finding ID and links only
verified options. Six PR checks cover diverged history, missing setup, unavailable
comparison, unrelated assertion failure, command reporting and separate JS
findings for numeric zero and false.

Ran the pinned install, review and verification steps locally on macOS. With a
changed candidate probe, the target payment scenario compared 6/6 and found only
the 0 to 5 fee at 100. TypeScript compared 3/3 and changed only the empty object.
Both examples verified base pass / head fail and the reverse in separate folders.
HTTP compared 1/1, reported 0 to null and offered no test. The local runs used
Node 26.9.0. The JS workflow check and TypeScript export also passed on Node 24.24.0.

The focused suite passed 53 tests. The full suite ran 255 with two known expected
failures and no skips. All five examples passed 21 existing tests per side and
verified the selected outcomes. Actionlint checked the workflow, example and
all three guide snippets. All 33 checks on the installed wheel passed. Local
links, public content and whitespace checks passed.

Hosted validation remains open. Test the reusable workflow from a reviewed SHA
on a trusted internal PR and inspect the download link and archive layout.
The Session 13 hosted run covers only the earlier workflow. No tag, release
or pilot decision was made.
