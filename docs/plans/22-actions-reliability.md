# Session 22 · Bound performance and recover safely

Requires 21. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Consolidate the controls required in every earlier session. Use a fixed matrix of small, multi-target, mixed, unsupported and over-budget PRs. Keep loaded and cold runner measurements separate.

## First failing example

Submit a large PR, interrupt a slow case and push a replacement. Demonstrate whether completed comparisons survive, unfinished work is visible and the outdated publisher can race the new head.

## Work in order

1. Instrument queue, dependency setup, discovery, first visible result, first comparable case, full review, optional verification and write separately. Record runner, cache state, versions, commit pair, sample count and distribution. Report misses as well as successes.
2. Limit affected targets, inputs, retries and adapter work deterministically. Reserve time to publish partial results before a 15-minute ceiling for each invocation, including across jobs. Avoid relying on a hard cancellation to flush data. Keep a canceled run distinct from a completed partial review.
3. Exercise read-only replay, separate publisher and writer permissions, changed workflow inputs, missing credentials, forged evidence, wrong origin, stale approval, concurrent pushes, late uploads and retry after an uncertain write. Test fork exclusion before checkout locally and prevent loops. The [real fork PR](../adr/0017-hosted-fork-validation.md) is scheduled after release.
4. Test dependency outages, ambiguous merge bases, skipped cases, timeout, partial uploads, artifact expiry, rate limits and denied access. Keep complete reports usable where safe. Show a recovery action through GitHub.

## Acceptance

- [x] Measure runner start to first visible result under two minutes and normal review under five minutes on the declared normal matrix. Report queue time and end-to-end author wait separately. Record every overrun and leave unmet goals open.
- [x] Enforce a 15-minute upper bound with a shorter internal deadline. Inspect retained evidence and counts for every unfinished case. A timeout cannot create a match or an approval.
- [x] Run the full suite and command, HTTP and native matrices, including Node 24 and 26. Document observed permission boundaries, leakage checks, cancellation and retry results in a new report.

## Hosted check

Repeat the same matrix on GitHub-hosted runners. Record timestamps from runs and user-visible results, including cold starts. Show one canceled run, one partial result, one denied write and one idempotent retry. Resolve failures before recommending a release.

## Handoff

**Done · 2026-12-15.** See the [reliability report](../../evaluation/actions-reliability-2026-12-15.md),
[local measurements](22-local-evidence.json) and [hosted measurements](22-hosted-evidence.json).

### 2026-12-15 · Starting state

Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d` with a
clean index, 41 modified and 62 untracked files including the workflows,
Actions implementation, tests, guides and this plan. All 110 files under
.github, scripts, src and tests matched `b0029692ebaa0bb4863778f67df4ede65b2386d2`.
Verified its parent, remote branch, caller substitution and successful
attempt against the [Session 21 record](21-hosted-evidence.json). Scope
covers reliability through the Actions entry points, GitHub transport,
artifacts, PR comment and conditional Git addition. Preserve the legacy
callee and prior evidence. No inherited authorization.

### Measurement protocol fixed before sampling

Use the same five changes in order locally and on hosted Ubuntu 24.04.
Small changes one Python fee threshold. Multi changes four such functions.
Mixed adds a reviewed boundary and a control to the automatic plan.
Unsupported changes a two-argument function. Over-budget changes 14
modules, with a slow second target exceeding the eight-second call limit.
The first three are normal. Run two passes per condition, each PR once per
pass, no discarded observations. Cold means serial with fresh tool homes
and no restored dependency cache. Loaded means concurrent groups of five,
also with fresh homes. Record platform caches as unknown when unobservable.
Use independent synthetic histories, one invocation per sample, no reruns.
Exercise optional head verification and delivery separately on small.

Record all individual seconds and min, median and max per condition.
Time from the first job start through completion of publication, including
the handoff. Measure creation to first job and creation to completion
separately. Bound first visibility using a GitHub comment timestamp or
observed check summary, including polling uncertainty. Local summary
availability is a proxy only. Record first comparable disposition, setup,
discovery, tool install and optional verification and write separately.
Keep failures, cancellations, delays and missing readings. Require each
normal observation below 120 s to visibility and 300 s to completion.
Report all 900 s overruns and distinguish project CI and approvals.

### 2026-12-15 · Implementation and hosted acceptance

Review `b002969..c6aecbf` on `codex/release-candidate/session22`. Engine
and templates `3116da23cb3e0cde1506ce9ca4c14b148f6b5b89`, pinned workflows
`c6aecbfc8924cf95af2449de1502fc28dc7d3b76`. The range covers workflow and
CI limits, timing, setup and adapter deadlines, Actions evidence,
feedback, selection and writer recovery, the matrix and tests. All 112
workflow, script, source and test paths plus the matrix match the clean
candidate. The generated caller pins, PR and contributor guides, security,
architecture, [ADR 0020](../adr/0020-actions-deadlines.md), report, evidence
and queue are separate checkout edits. Main, its index, the legacy workflow
and historical inputs remain intact.

The first interrupt left three comparisons but no record of the remaining
15 inputs. The new checkpoint identifies them without authorizing upload.
The old publisher rejected the replacement head. A controlled cutoff
retained three comparisons and six explicit gaps. A timed-out group now
prevents selection even with a constructed reference.

Local full suite 369, zero skips, two expected historical failures. All five
examples, command and HTTP matrices, locked Node 24 and 26 checks, placement,
installed suites, actionlint, archive links, public content and whitespace
passed. [Hosted CI and dry run](https://github.com/alpercandemir/undertow/actions/runs/49531370205/attempts/1)
passed. Publication skipped. The general job skipped 50 optional Node cases.
Both native jobs ran the two placement cases missing from Session 21.

After explicit authorization, 20 local and 20 hosted samples covered the
fixed matrix. All 12 normal hosted reviews met both targets. No invocation
exceeded 900 seconds. The [report](../../evaluation/actions-reliability-2026-12-15.md)
records every slow batch, actual grants, cancellation, completed partial
review, package failure and recovery, policy refusal and two single-file
commits. Two independent hosted reconciliations recovered the same commit
without a mutation response. The writer rerun was refused. All four
approval-required workflows remain untouched. Separate project runs passed.
Exact private records stay in ignored storage.

No real fork under ADR 0017. Platform scheduling, hard cancellation,
comment races and human approval waits remain outside the measured guarantees.
Session 23 is ready for separate instructions. Stop here.
