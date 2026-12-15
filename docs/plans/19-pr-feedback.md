# Session 19 · Show a check and reconcile one PR comment

Requires 18. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Make the PR the review surface. Reuse the [comment publisher](../../actions/replay-comment/publish.py) where it fits. Keep engine outcomes separate from presentation and repository branch rules.

## First failing example

Replay the payment PR twice, then fix the threshold. The current job only updates the Actions summary. Expect one updated comment for the finding and removal or resolution of the obsolete warning after the fix.

## Work in order

1. Handle internal PR open, reopen and synchronize events. Cancel superseded reviews per repository and PR. Keep a separate concurrency group for decisions. Recheck the open PR and exact head before publishing, including late completions.
2. Render input, typed before and after, abbreviated commits, case counts, skipped reasons and evidence link. Keep full identity in the run. Bound sizes and escape markup, mentions and control characters. Never render arbitrary raw program output.
3. Use a fresh publisher with minimal comment access and no project checkout. Validate report origin and schema, then reconcile only the authenticated Undertow comment. Respect user comments, copied markers, concurrent retries and permission failures.
4. Follow the [result table](../pull-requests.md#planned-pr-feedback). Keep the check advisory and provide detailed run evidence on every completed review. Introduce the selection link only when the action it promises is usable.

## Acceptance

- [x] Extend [comment tests](../../tests/test_replay_comment.py) for all supported reports, mixed coverage, malicious-looking text, stale runs and a missing write grant. Preserve the original result if publication fails.
- [x] One meaningful comment per PR at most. Matching and no-target reviews create no noise. An unavailable comparison states the reason and never looks like full coverage.
- [x] Prove a delayed run cannot replace the current result. No event produces a test or application commit.

## Hosted check

Capture the comment identity and check before and after two pushes, a fix, a no-target update and a setup failure. Inspect a denied comment grant and the private-data controls. Record the actual GitHub conclusion alongside the descriptive status. [ADR 0017](../adr/0017-hosted-fork-validation.md) moves the real fork PR check to after release.

## Handoff

**Done under the [revised scope](#scope-decision).** The earlier resume instructions below describe the original scope.

2026-12-15 · Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`.
The index was clean. 36 modified and 42 untracked files included the
Session 14–18 implementation, tests, guides, decisions and planning work.
Code, tests and workflows matched the Session 18 integration tip
`0109de46a86137415b62e154b5ae889905e5ac21` with engine
`848e2d065af488a80dbdea27dd2d64f111a0c150`. The local caller already
pinned that tip. Scope is PR feedback and its trust boundary only.

### First failure and implementation

[Showcase #24](https://github.com/alpercandemir/undertow-showcase/pull/24)
started with just the caller and a typed fee function. [Two attempts](https://github.com/alpercandemir/undertow-showcase/actions/runs/49496223724)
and [a further push](https://github.com/alpercandemir/undertow-showcase/actions/runs/49496407856)
compared 99, 100 and 101. Only 100 changed from numeric 0 to 5.
[The fix](https://github.com/alpercandemir/undertow-showcase/actions/runs/49496488799)
matched all three. All four checks succeeded. The assertion expecting one
comment before the fix failed with zero. Before changes, six historical
comment tests, six distribution tests, 17 automatic and 23 setup tests passed.

The [integration range](https://github.com/alpercandemir/undertow/compare/0109de46a86137415b62e154b5ae889905e5ac21...b4acc2ffd7897ed91b59d51ae9af6bf3b20c8c2e)
on `codex/release-candidate/session19` covers the caller, reusable review,
build notes, Actions summary, projection, archive validation, GitHub API and
publisher, installed, distribution, automatic and comment tests.
The delivered caller pins review and adoption to
`b4acc2ffd7897ed91b59d51ae9af6bf3b20c8c2e`. Both jobs use
`203f3670c294f215fce90afff9a01816b63616e5` for Undertow code.
The build substitutes the candidate SHA in the source example. Local
guides, [decision](../adr/0016-pr-feedback.md), final example pins,
roadmap and handoff are separate from the branch. Local main and the
index stayed unchanged.

The [first publisher](https://github.com/alpercandemir/undertow-showcase/actions/runs/49497615628)
omitted a JSON import. A transport test reproduced the failure.
The comparison, summary and both downloads survived. The next candidate
`d92cedfcf7250620af6d13130cf3026f75df93ce` created comment 7728616688,
updated it on a rerun and two pushes, retained it on a delayed replay and
removed it after the fix. Setup warning 7728740863 cleared on an empty plan.
The final revision also checks prior workflow identity and plan provenance,
shows both case origins and isolates publisher infrastructure failures.

### Hosted evidence

[The run ledger](19-hosted-evidence.json) records 26 attempts, including
the baseline and intermediate controls. Each head identifies the caller
commit. Each target was also the merge base. The workflow field identifies
both reusable workflow pins. Times are UTC. The ledger includes job
conclusions, actual grants, artifact IDs and digests, comment snapshots
and final check IDs. Permalinks to deleted comments are historical.

| Final control and run | GitHub conclusion | Evidence and conversation |
| --- | --- | --- |
| [#27 fee](https://github.com/alpercandemir/undertow-showcase/actions/runs/49498837653/attempts/1) | Success | 3/3 comparable, 0 to 5 at 100. Created [7728759986](https://github.com/alpercandemir/undertow-showcase/pull/27#issuecomment-7728759986). |
| [Push](https://github.com/alpercandemir/undertow-showcase/actions/runs/49498979261/attempts/1) and [concurrent rerun requests](https://github.com/alpercandemir/undertow-showcase/actions/runs/49498979261/attempts/2) | Success | Same ID. Two requests resulted in one attempt 2. The comment links to archive 16859517353. |
| [Rerun the older head after attempt 2](https://github.com/alpercandemir/undertow-showcase/actions/runs/49498837653/attempts/2) | Success | Review reproduced the older finding. Publication stopped at freshness. The complete conversation was byte-identical. |
| [#24 partial](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499145535) | Success | 3/4 comparable. One unsupported return. Finding 7728806924 visible. |
| [Threshold fixed](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499306102) | Success | 3/3 unchanged. Removed 7728806924. |
| [Failed head setup](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499447308) | Failure | Setup diagnostics only. Created 7728848477 with recovery guidance. |
| [No target](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499591194) | Success | Descriptive skip. Zero attempts, coverage unknown. Removed 7728848477. [Controlled copy](https://github.com/alpercandemir/undertow-showcase/pull/24#issuecomment-7728629600) untouched throughout. |
| [#26 invalid configuration](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499340958) | Failure | No artifact. Updated [7728642482](https://github.com/alpercandemir/undertow-showcase/pull/26#issuecomment-7728642482) once. |
| [#25 old caller grant](https://github.com/alpercandemir/undertow-showcase/actions/runs/49497909113) | Startup failure | GitHub refused Actions read and pull requests write before starting any job. |
| [Reduced grant control](https://github.com/alpercandemir/undertow-showcase/actions/runs/49499348031) | Success | A separate test pin reduced the publisher to pull requests read. HTTP 403, no comment, publication warning and both verified options retained. |

Ubuntu 24.04 comparison jobs received Contents and Metadata read. Publishers
also received Actions read and PullRequests write except the read-only controls.
Adoption skipped. Inspected the browser summaries, PRs, REST checks, logs and
37 available archives. ZIP digests, ordered plans, receipts and comment step
identities matched. The first pre-change attempt's two archives returned
404 after rerun. Its IDs and digests come from upload logs. Thirty available
verification records showed opposite outcomes. The synthetic application
print and invalid configuration sentinel were absent from inspected logs,
summaries, comments and downloaded evidence. Every PR commit matched its
local synthetic history. All four PRs remain drafts. No generated commit,
default branch change, tag, publication, merge or pilot change took place.

### Checks and remaining work

Local Python 3.12.13 with the pinned dependencies ran 323 tests in 368.475 s,
up from 301. No skips or unexpected failures. The historical expected
failures are `test_configuration_table_threshold` and
`test_threshold_assigned_inside_helper`. An intermediate run loaded older
API fixtures while the publisher was changing and reported two missing
workflow metadata errors. Both subsequent full runs passed.

- 21 comment and API tests, 24 automatic and archive tests, 23 setup checks,
  six distribution checks, 53 focused replay tests and 10 reliability tests passed.
- 29 adapter tests, 13 Python adapter, six coordinator, 22 command including
  three fixtures and 24 HTTP tests passed. Python, command and HTTP each
  passed six shared checks. Five examples passed 21 existing tests per side.
  Four base and one head choice verified.
- Node 24.24.0 and 26.9.0 each passed 42 native, six shared and 40 installed
  tests with clean locked TypeScript 5.9.3. Actionlint 1.7.12, public content,
  archive links and whitespace checks passed.
- [CI and release dry run](https://github.com/alpercandemir/undertow/actions/runs/49498824049)
  attempt 1 took 292 seconds. Five CI jobs and candidate passed with Contents
  and Metadata read. Publish skipped. General Linux discovery ran 323 tests
  with 47 optional skips and the two expected failures. Each Node job passed
  six shared, 42 native, nine planner and 40 installed tests. Existing CI pins
  still warn about Node 20. All five [candidate files](https://github.com/alpercandemir/undertow/actions/runs/49498824049/artifacts/16858797691)
  matched the clean local build byte for byte.

**Resume Session 19 only.** No authorized fork fixture was available.
Showcase listed no forks and the authorization covers only the two named
repositories. Forty-eight local expression checks exercised internal and fork
events, including reopening and cancellation. They cannot establish GitHub's
fork behavior. With an authorized synthetic fork, open a draft against a
dedicated Showcase target, inspect the actual skipped jobs, verify no checkout,
comment or commit and record the run before reassessing completion. Session 20
remains pending. Retain the [mutation race and recovery limits](../adr/0016-pr-feedback.md#ownership-and-freshness).

### Fork validation preflight

2026-12-15 · Resumed on `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`
with a clean index, 37 modified files and 47 untracked files. This update
changes only this handoff, the [queue](../roadmap.md#implementation-queue)
and the [separate preflight record](19-fork-preflight.json). The original
26 attempts and the first failure on #24 remain unchanged.

Fetched only the Session 19 integration ref. Verified ancestry from the
Session 18 tip and compared the local workflows, sources, scripts and tests
with the candidate above. The publisher matched the engine commit. The
existing CI and dry run succeeded with publish skipped. The downloaded ZIP
matched GitHub's digest and all four manifest entries verified. Applying the
build substitution to the candidate's example reproduced both the distributed
caller and the local example byte for byte. No code or pin changed.

GitHub listed zero forks. All 27 PRs and 73 visible `pull_request` runs
had matching repository IDs. PRs #16–27 remained open drafts at their
recorded heads. No alternate owner or eligible PR was available. No remote
writes occurred. There is no fork run, GitHub conclusion or observed guard
skip. The earlier local checks cannot establish this outcome.

Fresh local checks passed for comment publication and the API (21),
automatic plans and archives (24), setup (23), distribution (6), focused
replay (53) and reliability (10). Adapter, coordinator, command, HTTP and
shared checks passed at the counts above. The five examples passed 21
existing tests per side and verified four base choices and one head choice.
The separate discovery corpus reproduced 11/15 automatic hits and 15/15
with reviewed inputs. All three unchanged controls matched.

Python 3.12.13 discovery ran 323 tests in 396.979 seconds with the same
two expected failures, zero skips and no unexpected failures. Node 24.24.0
and 26.9.0 each passed 42 native, six shared and 40 installed tests with
clean locked TypeScript 5.9.3 installs. Actionlint 1.7.12, archive links,
public content and whitespace checks passed.

**Resume Session 19 only** with an authorized writable Showcase fork or
an existing eligible draft and run. Use a dedicated non-default target
containing only the pinned caller and typed fee function. Keep the caller
identical and change only `amount >= 100` to `amount > 100`. Verify distinct
repository IDs, inspect the run and prove review skipped before checkout,
publication and adoption stayed inactive, and no workflow artifact, comment
or commit appeared. A suppressed run, pending approval or startup failure
leaves this check open. Session 20 remains pending.

### Scope decision

2026-12-15 · [ADR 0017](../adr/0017-hosted-fork-validation.md) supersedes
both earlier resume instructions. The local checks and 26 recorded attempts
cover the remaining Session 19 requirements. The real fork PR is still
untested and tracked [after release](../release-notes.md#post-release-fork-validation).
No runtime, workflow, pin or evidence changed. [Session 20](20-review-decision.md)
is ready for a separate session.
