# 0016 · Reconcile one advisory comment from a fresh runner

Accepted on 2026-12-15 for [Session 19](../plans/19-pr-feedback.md).
Extends [the Actions lifecycle](0012-actions-lifecycle.md) and
[ordered plan](0015-automatic-plans.md). The disabled choice and separate
decision concurrency group stay unchanged.

## Origin and projection

Keep one caller. GitHub [limits the permissions of a called workflow](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
to the caller's grant. A missing grant can prevent even the read-only job
from starting. Upgrade the caller and both pins together. Only the fresh
publisher gets Actions read and pull requests write. Contents read permits
the [merge-base comparison](https://docs.github.com/en/rest/commits/commits#compare-two-commits).
Never check out consumer content in this job.

Use the Actions upload step's ID and digest, the event, the live internal
PR and [GitHub run metadata](https://docs.github.com/en/rest/actions/workflow-runs)
together. Require both external workflow paths at one full revision.
Check the referenced review file byte for byte against the trusted template
after substituting its three engine pins. This avoids a commit containing
its own ID. The PR association in an old run can reflect the current branch
tip. Use the run's own head SHA and recheck the open PR.

Check [artifact metadata](https://docs.github.com/en/rest/actions/artifacts),
including both repository IDs, head, run, attempt-specific name, size and
digest. Drop credentials at the storage redirect. Bound the ZIP to 8 MiB
compressed and expanded, 24 entries and 4 MiB per file. Read exact members
in memory. Ignore supplied Markdown. Validate the plan, groups, environments,
receipts, inputs, case links, observations and totals before rendering.
Only fresh plan v1 runs can authorize a comment. Historical behavior v1
and v2 readers remain available independently. No receipt authenticates
the program that ran on the trusted comparison runner.

## Ownership and freshness

The historical publisher used a bot login and a marker. Other workflows
can post as the same bot. Bind each successful mutation to the actual
comment ID and exact body digest in a completed publisher step name.
GitHub retains [jobs by attempt](https://docs.github.com/en/rest/actions/workflow-jobs)
even when rerunning removes access to earlier artifacts. Locate the
step using the marker's run and attempt. Require the matching repository,
PR, caller, immutable workflow references, job, bot ID, bot type and issue URL.
A copied body has another comment ID. Never use the PR description to
suppress findings. If ownership is ambiguous or unavailable, stop.
A trusted maintainer can inspect and remove an orphan before retrying.

Serialize publishers by PR. Before each [comment mutation](https://docs.github.com/en/rest/issues/comments),
check the active attempt, newer same-head PR runs, current internal branch
pair and open state. Fail closed on truncated lists, stale results and
uncertain writes. Do not retry a POST in place. GitHub offers no atomic
head condition on issue comments. A push or cancellation between the last
read and the write can briefly leave stale feedback. Interruption before
the identity step completes can leave an unproven comment. A new review
can replace a proven comment. Deleted job history can require manual recovery.
A workflow author with equivalent grants is inside the trust boundary.

## Effect on checks

The original comparison and artifacts survive a publication warning.
A finding can be intentional. No eligible target is a descriptive skip with
unknown coverage. A setup or comparison failure remains a failed review.
The publisher cannot select a test or write repository contents.
