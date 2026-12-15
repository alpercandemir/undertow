# Session 21 · Verify and commit the selected test

Requires 20. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Replace the eager pair of exports with one explicit adoption request. Use [the proof contract](../adr/0006-adapter-frames.md), [native verification](../adr/0007-native-test-runner.md) and [the guarded writer](../adr/0013-test-adoption.md).

## First failing example

Count exports on a payment PR with no choice. The Session 14 job produces two. Require zero, then select base and require exactly one verified test in a new commit on the original PR branch.

## Work in order

1. Remove eager generation from PR review. Revalidate the current decision from Session 20. In a read-only job reconstruct the exact scenario and dependencies and generate only the selected expectation. Retain comparison evidence even when verification fails.
2. Detect established pytest or node:test layouts and produce a stable descriptive name such as `tests/test_payment_fee_threshold.py`. Refuse unsupported frameworks, ambiguous directories, collisions, symlinks, path escapes and reserved adapter names. Test placement against clean snapshots, including TypeScript import and build behavior.
3. Require identical test bytes across both sides, bound proofs and the expected opposite assertion. Confirm the proposed file is runnable in the selected layout. Stage only the approved file and proof metadata. Never offer a draft as verified.
4. Use a separate writer with no project execution. Revalidate actor, trusted workflow, decision, test digest, allowed path, proofs and open PR. Create one commit conditioned on the expected head. Never target the default branch. Honor protection rules on the PR branch. Never overwrite files or bypass protections.
5. Reconcile retries and concurrent submissions against the resulting Git tree. Link the commit, proof and real CI state. If keeping base breaks head, request a fix. Explain any GitHub approval prompt and never authorize another write automatically.

## Acceptance

The checks below use local histories and a GitHub API fixture. The hosted check is separate.

- [x] Run installed export tests and [native proof tests](../../tests/test_javascript_export.py) for both choices, setup failure, wrong observation, unrelated assertion, skipped test and changed bytes. Only verified options can reach the writer.
- [x] Prove no writes on permission loss, moved heads, changed target settings, ambiguous paths, private inputs or expired evidence. Include a race immediately before the commit. Replaying one decision creates at most one file and one commit.
- [x] Inspect the exact diff. No application changes, second PR, overwritten tests or silent fallback. A later run can still verify a new finding in the same repository.

## Hosted check

- [x] On dedicated trusted branches test original and changed choices separately. Check the parent SHA, resulting file and project test discovery. Show the failing base-preserving case, the author’s fix and the new passing suite. Also record a rejected stale request and denied write.

## Handoff

**Done · 2026-12-15.** [Hosted acceptance](#hosted-acceptance) completed.

Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`,
clean index, 37 modified and 54 untracked files. All 105 workflow, script,
source and test files matched Session 20 candidate `17d7811dab5700572c585a149ead189273af16da`.
The separate caller pins, guides, plans, ADRs and evidence predate this work.
Verified its parent `7637c99610a8469694fb19180fd6d06520240240`, remote branch,
[successful dry run](https://github.com/alpercandemir/undertow/actions/runs/49511216036/attempts/1),
clean build manifest and generated caller against the [hosted record](20-hosted-evidence.json).
Scope covers automatic review without exports, one explicitly selected proof
and a guarded commit. Previous previews authorize nothing.

### Local implementation and evidence · 2026-12-15

Built a separate full-history copy from the verified Session 20 candidate.
The local range `17d7811..b002969` on `codex/release-candidate/session21`
contains engine and templates `daac046ae37e12f44f98379b2da057359e3929cc`
and workflow pins `b0029692ebaa0bb4863778f67df4ede65b2386d2`.
Review the caller, review and adopt workflows, build notes, decision and
feedback readers, plan, adapters, [verifier](../../src/undertow/adoption.py),
[proof and path checks](../../src/undertow/proposal.py), [writer](../../src/undertow/writer.py)
and tests in that range. The generated caller pins, guides, decisions,
roadmap and [local evidence](21-local-evidence.json) are separate checkout
edits. All 110 workflow, script, source and test files match the candidate.
Main and its index, the legacy callee, frozen inputs and earlier evidence
remain intact.

The installed payment example initially verified both options. Requiring
zero records failed with `2 != 0`. Removing eager export preserved the
Session 14 cases, findings and coverage with zero verification files.
The fresh dispatch now verifies only one expectation. The writer receives
the test and proof separately and adds only the test. See [ADR 0019](../adr/0019-selected-test-commit.md)
for supported direct calls, layouts, trust and race limits.

Two local payment histories used the built caller and the same finding at
100. On each branch two tests initially passed. Each addition changed only
`tests/test_payment_fee_5179b728d53e.py` at mode `100644`.

| Choice | Parent → test commit | Independent pytest result |
| --- | --- | --- |
| base | `b5c5e14` → `96bca3e` | Two passed. The selected assertion expected 0 and observed 5. Separate author fix `7176c98` changed only payment.py and all three passed. |
| head | `9302753` → `9be5110` | All three passed. The test expected 5 and failed on base with 0. |

[Verification tests](../../tests/test_adoption.py) cover ordinary discovery,
clean TS imports, an additional native group, typed observations, hidden
inputs, an edited target probe and rejected placements. [Writer tests](../../tests/test_writer.py)
cover revoked permission, protected branches, expired or substituted
proofs, a changed head at mutation, a denied mutation, uncertain success
and competing choices. Replaying the decision added nothing. A fresh
review and dispatch then added a second finding in the same repository.

### Checks · 2026-12-15

The working tree ran 355 tests before the last live target check. The
clean candidate ran 356 tests in 403.045 s on Python 3.12.13 and Node 24.
Both had zero skips and only the two historical expected failures
`test_configuration_table_threshold` and `test_threshold_assigned_inside_helper`.
The previous suite had 335 tests.

- Passed 53 focused replay, 15 decision, 21 feedback, six distribution,
  23 setup, 24 automatic and archive, 10 adoption and eight writer tests.
  The separate adapter, coordinator, command, HTTP and reliability checks passed.
- Node 24.24.0 and 26.9.0 with locked TypeScript 5.9.3 each passed 42 native,
  six shared, nine planner, two placement and 40 installed checks.
- Five examples passed 21 existing tests per side. Four base and one head
  expectation verified. Automatic discovery found 11/15 changes, reviewed
  inputs 15/15 and all three unchanged controls matched.
- Actionlint 1.7.12, both sparse imports without site packages, caller and
  callee templates, four manifest entries, archive links, public content
  and whitespace passed. The candidate caller SHA-256 is
  `fe85932d00d9ad56565df40db7b0abfe11ff00cefa767d8f362985fedd506e9c`.

### Initial preflight

Read-only preflight confirmed the owner, origin and unused candidate branch.
The proposed separate private consumer was absent. No remote write was
authorized or performed during that preflight. The later approval and
results below supersede this initial limitation.

### Hosted acceptance

2026-12-15 · Resumed Session 21 on the same main revision and clean index with 41
modified and 61 untracked files. The owner explicitly authorized the exact
candidate, a new private synthetic consumer, draft PRs, comments, manual
decisions, two test commits, a separate author fix and refusal controls.
Pushed only `b0029692ebaa0bb4863778f67df4ede65b2386d2` from the clean
full-history copy to `codex/release-candidate/session21`. Both remote
callees matched. The [candidate check](https://github.com/alpercandemir/undertow/actions/runs/49525444785/attempts/1)
passed all five CI jobs and the dry run. Publication skipped. The downloaded
ZIP, manifest and four files passed their digest checks. All four files
matched the clean local build. The [hosted record](21-hosted-evidence.json)
keeps the candidate identity, actual permissions, timings and checks separate
from the [initial local record](21-local-evidence.json). Exact private refs,
attempt links, job records, archives and state snapshots stay in ignored storage.

Three new draft PRs used the generated caller and an independent payment
suite. The opening suites each passed two tests. Each automatic review
compared 99, 100 and 101, confirmed one finding, posted one comment and
uploaded only comparison evidence. A writer followed the comment links
and submitted the actual GitHub form five times on the default branch.

| Selection | GitHub result | Observed effect |
| --- | --- | --- |
| Unchanged `skip` | Success | No test or branch change. |
| `base` on a PR sourced from the default branch | Refused | Stopped at the current-head guard before consumer checkout. |
| `base` on the original-behavior branch | Success | Added one test for 0. The summary requested an author fix. |
| `head` on the changed-behavior branch | Success | Added one test for 5. |
| First branch's old reference after its test landed | Refused | No second commit. The head had moved. |

Both refusals and skip left branch tips, PRs, comments and artifact sets
unchanged. The hosted denial exercised branch policy. API permission loss,
a denied mutation and the last-moment head race remain local controls.
The read-only verifier received Actions, contents and pull requests read.
Only the fresh writer received contents write. For each choice, the Git
parent matched the reviewed head and the tree added only one regular
11-line test.
Both proof pairs and the new blob matched the exact local test bytes.
The proofs remained in the dispatch artifact.

Both writer summaries initially saw no project Actions run at the new SHA.
GitHub then displayed **2 workflows awaiting approval** on each PR. All four
automatic runs reported `action_required` with zero jobs. The reviewer left
the approvals untouched and ran only the payment suite on each exact tip.

- Keeping base discovered three tests. Only the new assertion failed,
  expecting 0 and observing 5. A separate author commit restored the
  inclusive threshold in payment.py alone. The automatic suite then
  passed all three. Undertow cleared its obsolete comment. Only a new
  test differed from the target, so replay reported no eligible target
  and unknown coverage.
- Keeping head discovered and passed all three tests. Both tests originally
  present on the branch still passed in each exercise.

GitHub's general CI job ran 356 tests with 50 optional Node skips and the
same two expected failures. Separate Node 24.22.3 and 26.13.1 jobs each
passed 42 native, six shared, nine planner and 40 installed checks. The two
new native placement cases ran locally on both majors. The hosted native
jobs do not select those two tests. The existing Node 20 action warning
remains. The hosted consumer exercised Python.

Only the session record, new evidence, queue and guidance changed on resume.
No runtime or pin changed. All three PRs remain drafts. Existing default
branches, settings, prior trials, release and pilots stayed untouched.
The real fork check remains deferred under [ADR 0017](../adr/0017-hosted-fork-validation.md).
Session 22 is ready for a separate session. Stop here.
