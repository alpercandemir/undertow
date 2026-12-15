# 0020 · Account for time across Actions jobs

2026-12-15 · Session 22 candidate. Extends [ordered plans](0015-automatic-plans.md),
[publication](0016-pr-feedback.md) and [delivery](0019-selected-test-commit.md).

## Clock and handoff

A review and an adoption are separate invocations. The old 15 + 3 and
15 + 5 minute job limits allowed both paths to exceed 15 minutes of active
work. Give either first job ten minutes and its successor four. Refusing
the wrong ref still takes a separate, mutually exclusive one-minute job.
Start the work clock before checkout. Account for elapsed wall time once
on entering each process and use monotonic time within it.

| Stage | Bound and accounting |
| --- | --- |
| First runner | 480 seconds from the initial clock step to the internal work deadline. Reserve the rest for evidence, upload and cleanup. An upload step gets one minute. |
| Discovery and preparation | Plan construction gets 45 seconds. All adapter environments share 180 seconds. Each installer process gets at most 90. Use one transport retry for pip and npm downloads. |
| Replay | Keep the six automatic targets, 12 generated inputs per target, one reviewed group of at most 40 cases and two to five repeats. Limit each replay to 45 seconds, each batch and confirmation to eight, under the remaining invocation budget. |
| Verification | The same admission deadline includes reconstruction and both proof pairs. Each verification call gets at most 30 seconds. |
| Fresh publisher or writer | Before checkout, read the first job's start from the current GitHub attempt. Stop if missing, ambiguous, in the future or at least 660 seconds old. Never rely on a timestamp supplied by project execution. |
| API operations | Stop at the earlier of 840 seconds from first job start or 210 seconds from the second clock step. Decline mutations in the final 60 seconds. Reconcile using Git reads only. Retry a timed-out or disconnected reconciliation read once. |

These limits govern admission and subprocess timeouts. They cannot force
GitHub to allocate a runner, return a recorded job, interrupt filesystem
work or finish post-job cleanup on time. A late runner can still start its
age check. A server can finish an already submitted request after a client
timeout. Record scheduling, clock resolution and actual overruns separately.
Do not turn a missing result into a timing success.

## What survives

Record the ordered remaining group and case IDs in an atomic runner-local
checkpoint before setup and after each receipt. Keep it outside the upload.
A canceled run can lose all local files. It has no completed review to
publish. During a controlled stop keep trustworthy group reports and
explicitly account for every unreported group. An Actions-only
`incomplete` record contains the ordered case IDs, a fixed reason, counts
and zero findings. The reader reconstructs and checks this exact shape.
Each record still has its own receipt, group binding and environment digest.
Setup failure records unfinished IDs in the setup diagnostic instead.

Retain the coordinator's distinction between a failed batch, an unconfirmed
difference and work left unevaluated. An interrupted invocation may retain
observed differences. Display those for review only. Suppress selection
for missing, unavailable or unconfirmed comparisons and time-limited cases.
Recheck eligibility even for a manually constructed reference. Finding
limits remain distinct. A rerun grants no new authority. GitHub comments
still lack an atomic head condition. Keep the last freshness read and show
the exact head so a reviewer can identify an obsolete comment.
