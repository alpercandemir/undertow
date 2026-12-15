# Session 22 · Actions reliability

15 December 2026 · [Plan and sampling rules](../docs/plans/22-actions-reliability.md) · [Deadline decision](../docs/adr/0020-actions-deadlines.md) · [Local observations](../docs/plans/22-local-evidence.json)

## Scope and reproducibility

Start with the Session 21 workflow commit `b0029692ebaa0bb4863778f67df4ede65b2386d2`.
The [new engine](https://github.com/alpercandemir/undertow/commit/3116da23cb3e0cde1506ce9ca4c14b148f6b5b89)
and [workflow pins](https://github.com/alpercandemir/undertow/commit/c6aecbfc8924cf95af2449de1502fc28dc7d3b76)
were built in a separate full-history clone. The [candidate run](https://github.com/alpercandemir/undertow/actions/runs/49531370205/attempts/1)
passed five CI jobs and the dry run. Publication skipped. The uploaded
ZIP matched its GitHub digest. Its manifest and all four entries matched
the clean local build byte for byte. The generated caller SHA-256 was
`59ae123e050706e6861cbc714b66678fe4b3b7d08245b2501101d47ae426a644`.
The template and the generated file have different pins by design.

[Fixture definitions](actions_reliability.py) change an inclusive fee threshold
to an exclusive one. A fee at 100 changes from 0 to 5. This is a finding.
A reviewer still chooses which behavior callers should receive.

| Fixture | Planned | Comparable | What happened |
| --- | ---: | ---: | --- |
| Small | 3 | 3 | Two controls and one difference. |
| Multi | 12 | 12 | Four changed functions, one difference each. |
| Mixed | 4 | 4 | The reviewed boundary also has automatic provenance. The extra control remains distinct. |
| Unsupported | 0 | 0 | A two-argument declaration was skipped. Coverage unknown. |
| Over-budget | 18 | 15 | Five differences, ten matches, three unavailable. Six targets skipped and two more paths excluded. |

The first three are normal. Use two passes per condition. Each pass runs
the five scenarios in table order or submits them as one loaded batch.
Cold means a fresh tool environment and serial matrix submissions. Loaded
means five independent submissions together. Neither condition restores
a project cache. Machine image caches and operating system page caches are
uncontrolled. No samples removed. Keep the separate replacement, outage,
selection and delivery exercises outside the latency distribution.

## Local results

macOS 27.2.1 arm64, Python 3.12.13, Git histories with a separately advanced
target, Node 24.24.0 on PATH. The matrix exercises Python. A fresh virtual
environment installs the candidate wheel and dependencies from a local wheel
directory on every run. Download and build time are excluded. Other suites
used the same workstation. These runs do not measure GitHub scheduling,
network installation or user visibility.

To repeat, put the built wheel and the wheels for its pytest extra in a
fresh directory. Use the generated caller and both exact revisions above,
with the contributor dependencies installed.

```sh
python3 -B evaluation/actions_reliability.py --wheels "$wheels" --caller "$build/undertow.yml" \
  --engine "$engine" --revision "$workflow" --output "$(mktemp -d)/matrix"
```

Each cell gives minimum / median / maximum seconds over six normal reviews.
Start immediately before tool creation. The first comparable case is timed
when the coordinator records a match or confirms an isolated difference.
The summary bound is process return with a readable summary. Completion
includes local ZIP validation and the simulated publisher. A quiet review
uses the archive projection alone.

| Stage | Cold | Loaded |
| --- | ---: | ---: |
| Tool creation and install | 2.035 / 2.071 / 2.117 | 2.206 / 2.260 / 2.352 |
| Dependency preparation | 0.026 / 0.055 / 0.112 | 0.029 / 0.060 / 0.123 |
| Discovery | 0.027 / 0.037 / 0.103 | 0.028 / 0.041 / 0.119 |
| First comparable from start | 3.212 / 3.473 / 3.718 | 3.450 / 3.716 / 4.055 |
| Local summary upper bound | 3.504 / 4.567 / 7.260 | 3.748 / 4.797 / 7.476 |
| Completion | 3.507 / 4.570 / 7.264 | 3.750 / 4.800 / 7.479 |

All 20 reviews produced the expected counts. The four slow batches exceeded
their eight-second limits. End-to-end local totals were 17.256 and 16.922 s
cold, 17.420 and 17.149 s loaded. All other local samples completed within
eight seconds. One separate head decision took 1.783 s for selection and
verification and 0.431 s for delivery through the Git-backed fixture.
Both proof pairs passed on head and failed with numeric zero on base.
The client lost the reply. One conditional addition was recovered from
the Git tree and replay added nothing. No automatic run generated a test.

## Interruption and integrity

A 14-module test waited at a FIFO inside the second target. Interrupting the
first implementation left a report and receipt for three comparable cases.
The missing checkpoint assertion failed. The old publisher rejected the
replacement head. The new runner-local checkpoint identifies the 15 remaining
cases and the first receipt. No completion marker, upload or comment follows
cancellation. The [controlled clock test](../tests/test_actions_reliability.py)
advanced time after one group and initially saw nine comparable cases instead
of three. It now retains three and records six unevaluated cases in order.
The finished archive remains readable even though the invocation fails.
The timeout control initially offered a finding reference. The new publisher
omits it, and a constructed reference cannot pass selection.

The 45-second group budget alone could allow 315 seconds across seven groups,
before setup, snapshots or upload. The [combined limits](../docs/adr/0020-actions-deadlines.md)
reserve evidence and delivery time. The local transition tests admitted 659
seconds and refused 660, a future timestamp and a missing one. The final
mutation gate also refused a slow privileged checkout that left too little
reconciliation time. Hard termination can still lose the directory. GitHub
queueing and service delays remain observable outside runner execution.

The [transport tests](../tests/test_actions_reliability.py) exercise an
incomplete download, expiry, lost access, HTTP 429, a head change during
download, missing credentials and a canceled result with an uploaded ZIP.
Prior feedback survives refusal. A valid read works after recovery. An
ambiguous merge base never reaches comparison. The [writer](../tests/test_writer.py)
rechecks the dispatch, caller, proofs and path before a single expected-head
addition. An API denial, last-moment push or permission loss cannot trigger
a fallback. Losing the mutation reply and the first tree read previously
left the commit unconfirmed. Retrying only reads recovered exactly one file
and one commit. A second attempt cannot select or commit another test.

The harmless runner token and application stream markers were absent from
local summaries, report files, comments and captured output. Installer
errors and API faults containing synthetic private text stayed out of
diagnostics. Command streams and HTTP request bodies have separate
projection checks. Reviewed inputs, selected results, public names and
generated source can still disclose data. Trusted internal branches and
public synthetic examples remain essential. Fork guards run before checkout
under local tests. No fork was created under [ADR 0017](../docs/adr/0017-hosted-fork-validation.md).

## Checks on the pinned candidate

The local full suite ran 369 tests on Python 3.12.13 with zero skips and
two expected historical failures, `test_configuration_table_threshold`
and `test_threshold_assigned_inside_helper`. The initial development run
ran 366 before the last three controls. The candidate added 13 tests to
Session 21's 356. GitHub ran 369 with the same two expected failures and
50 optional Node skips in the general job. Dedicated jobs supply native
coverage on each supported major.

| Runtime | Shared contract | Native | Planning | Placement | Installed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local Node 24.24.0 | 6 | 42 | 9 | 2 | 40 |
| Local Node 26.9.0 | 6 | 42 | 9 | 2 | 40 |
| Hosted Node 24.22.3 | 6 | 42 | 9 | 2 | 40 |
| Hosted Node 26.13.1 | 6 | 42 | 9 | 2 | 40 |

Both native jobs now include the placement cases omitted in Session 21.
The compiler lock selects TypeScript 5.9.3. The [five examples](replay-examples/README.md)
passed 21 existing tests on each revision. Four exports verified base and
one verified head. Automatic discovery identified 11 of 15 synthetic changes.
Reviewed witnesses identified 15 of 15. All three unchanged controls matched.
The fresh installed stock demo took 1.542 s for prerequisites, 0.652 s to
install offline, 2.635 s from install start through review and 3.596 s
through verification. Six inputs compared. The saved file passed on base
and failed at its assertion on head, distinguishing integer zero from false.

Focused local checks passed 53 replay, 29 adapter contract, 13 Python
adapter, six coordinator, 22 command including three fixtures, 24 HTTP,
ten replay reliability, 23 setup, 24 discovery and archive, 21 feedback,
15 decision, ten adoption, nine writer, six distribution and 12 Actions
reliability tests. Python, command and HTTP each passed the six shared
checks. Actionlint 1.7.12, all three sparse imports without site packages,
archive links, public content and whitespace checks passed.

## Hosted controls

The owner approved a separate private synthetic repository and draft
PRs with an independent pytest workflow. No previous consumer was used.
Only the approved candidate branch was pushed in Undertow. All private
run and attempt links, exact revision triples, artifact IDs, digests,
timestamps, logs of grants and before/after snapshots remain in ignored
storage. The engine and caller identities above apply to every comparison.

- Canceled the 14-module run during the comparison step and pushed a
  replacement. The first run concluded canceled, with zero artifacts and
  zero comments when inspected. The new run alone posted a comment with
  its own head. The slow function still existed on base. The completed
  partial archive retained 15 comparable cases, including five confirmed
  differences. The three cases in the timed-out batch remained unavailable.
  No selection link appeared. This observation does not prove that GitHub
  can interrupt exactly one input or atomically replace a comment.
- A nonexistent public wheel version stopped installation on head. Base
  was ready. The diagnostic identified all three unfinished cases, with
  no comparisons. Removing that requirement on the same PR produced a
  three-case review and replaced the diagnostic on the same comment ID.
  This is a resolution failure. The offline registry control ran locally.

## GitHub timing

The [hosted observations](../docs/plans/22-hosted-evidence.json) cover
20 separate draft PRs across two five-PR passes per condition. GitHub
hosted the jobs on Ubuntu 24.04 x86-64 with Python 3.12.16. The caller
grants and exact pins were constant. All approval and project CI timing
is separate. The loaded submissions also overlapped independent control
dispatches. The samples measure this project and runner pool only.

Use run creation to first job start for queue time. Tool time includes
setup-python and the isolated engine install. Dependency and discovery
durations come from the plan. Add the engine wall start and monotonic
offset to locate the first comparable disposition. First visibility is
bounded above by a verified new GitHub comment's creation second plus
one second. For quiet unsupported checks the upper bound is when the
client had actually downloaded a verified archive with the summary.
Polling can put that bound after run completion. These times measure
availability to reviewers. Human reading time is unknown. Completion
uses the completed run update including the publisher. Author wait
starts at PR creation. GitHub timestamps have second resolution.

Minimum / median / maximum seconds, six normal reviews per column.

| Stage | Cold | Loaded |
| --- | ---: | ---: |
| Queue | 2 / 3 / 3 | 2 / 3 / 3 |
| Tool installation | 7 / 8 / 11 | 7 / 8.5 / 11 |
| Dependency preparation | 0.007 / 0.020 / 0.041 | 0.007 / 0.014 / 0.064 |
| Discovery | 0.005 / 0.013 / 0.023 | 0.004 / 0.010 / 0.017 |
| First comparable from runner start | 11.656 / 14.175 / 19.211 | 11.955 / 14.387 / 20.467 |
| First visible upper bound | 28 / 29.5 / 37 | 29 / 33.5 / 43 |
| Job transition | 2 / 2 / 3 | 2 / 2.5 / 3 |
| Completion from runner start | 30 / 31.5 / 40 | 32 / 36.5 / 45 |
| Author wait to first visible upper bound | 34 / 36 / 43 | 36 / 39.5 / 50 |
| Author wait to completion | 36 / 38 / 46 | 39 / 42.5 / 52 |

All 12 normal reviews met both targets. All 20 completed under 900 seconds.
No missing reviews, retries or discarded observations in the matrix.
Each of four unsupported reviews had no comparable time, unknown coverage
and no comment. The four large changes exceeded the eight-second batch
limit once each. Completion from runner start took 53 and 48 seconds cold,
45 and 45 seconds loaded. Each retained all five findings, reported the
three unavailable inputs and withheld selection. Archive contents and
upload digests matched for every sample. Automatic reviews generated zero
tests. The full-invocation cutoff was exercised with a controlled local
clock. No hosted review came close to that cutoff.

## Permissions, delivery and retry

GitHub job logs showed these effective permissions in the synthetic project.
All active jobs also received metadata read.

| Job | Contents | Actions | Pull requests |
| --- | --- | --- | --- |
| Review, independent pytest | Read | None | None |
| Publish feedback | Read | Read | Write |
| Verify selection | Read | Read | Read |
| Conditional writer | Write | Read | Read |
| Independent tree reconciliation | Read | Read | None |

The publisher and writer checked out pinned Undertow only. Project execution
remained read-only. The fixture used the generated one-file caller alongside
its independent project checks. No inherited secrets or fallback credentials
were used. Synthetic marker injection and outage simulations ran locally.
No marker surfaced in the inspected hosted logs or automatic archives.
There was no general test for secret leakage.

Six fresh dispatches used the default branch. Skip ended successfully.
A malformed reference, a PR sourced from the default branch and a stale
reference after delivery all failed validation. None reached project checkout
or writing. All 30 branch tips and the relevant PR, comment and evidence
identities were unchanged across each refusal and skip. The GitHub denial
tested branch policy. Transport-level denials and permission loss were local.

Two fresh head selections each added one regular mode 100644 test file
on a separate PR branch. Both parents matched their reviewed heads. Both
proof pairs matched the exact added bytes, passed on head and failed on base
with numeric zero at the intended assertion. Nothing else changed in either
commit. No follow-up decision occurred automatically.

| Hosted decision | Queue | Verify job | Verify step including tool install | Transition | Writer job | Commit step including checks | Runner to completion | Creation to completion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Recovery control | 3 | 38 | 11 | 3 | 32 | 26 | 74 | 77 |
| Small | 4 | 43 | 13 | 3 | 27 | 21 | 74 | 78 |

All values are seconds. Step durations are included in their job totals.
After the first write, two independent hosted read-only runs had the
original dispatch ID and no mutation response. Both downloaded the proof,
read the original tree and reconciled the exact same tip, message, sole
parent and complete tree with one new test. They took eight and seven
seconds from runner start. The separate writer-only rerun failed in
attempt two. Across both reads and that rerun the branch tips, PRs,
comments and artifacts stayed identical. The independent reads exercise
recovery without a response. No live network fault was induced. The
separate local transport test explicitly dropped the response and first
tree read. Stale selection alone would not demonstrate recovery.

All 26 independent PR suite runs passed across 24 drafts and two
replacement pushes. GitHub held both automatic workflows on each test
commit for approval. Four runs reported `action_required` with zero jobs.
No approval was submitted. Their wait remains open and is excluded from
review and verification times. Separate manual project runs on the exact
two new commits passed both tests each, taking nine and seven seconds
from runner start respectively. All PRs remain drafts. No release or
pilot decision follows from these results.
