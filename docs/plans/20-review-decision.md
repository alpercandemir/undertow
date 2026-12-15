# Session 20 · Choose one behavior in GitHub Actions

Requires 19. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Enable the decision form in the existing caller. The decision is explicit, reviewable and bound to one finding. This session stops at a validated selection and grants no branch write.

## First failing example

Use two findings from one PR. Copy a reference for the second, then push a new commit before submission. The current artifact download cannot express a decision. The new form must reject the stale reference even if the observation and ID recur.

## Work in order

1. Publish a copyable reference with the current finding. Link to the caller workflow. Use a required text reference and a static choice for original, changed or no action. Explain the effect of retaining base. Do not promise prefilled forms, inline check buttons or dynamic option lists.
2. On manual dispatch require the default branch, current repository write authority and a matching open internal PR. Resolve the trusted originating run and attempt, exact pair, target tip, effective settings, ordered case, evidence ID and observations as [specified in ADR 0013](../adr/0013-test-adoption.md).
3. Accept a single supported finding. Reject missing, malformed, ambiguous, expired, replaced, unrelated or superseded evidence. Reject unsupported adapters and reruns that lack a fresh decision. Do not run payloads from the reference.
4. Record the actor, time, selected expectation, intended branch and binding to the current run. Show a safe preview of the result. Until Session 21 label the interaction a preview. Never queue a preview as approval for a later write.

## Acceptance

- [x] Exercise both sides of the second finding, empty choice, skip and unsupported report. Leave zero generation or write calls in this session.
- [x] Test wrong branch, fork, closed PR, lost authority, same ID on a new commit, modified receipt, reordered cases, expired upload and competing attempts. Link to a new review when needed.
- [x] An engineer can complete the decision entirely through GitHub without a terminal, archive, second workflow file, custom app or provider key. [Hosted evidence](#hosted-evidence)

## Hosted check

Using default-branch caller definitions, trace a choice from the PR comment to Run workflow and the preview. Show denial on a non-default ref and on a moved PR head. Check the result from an account without write access where available. Record the actual form fields and run URL.

## Handoff

**Done on 2026-12-15.** The [hosted check](#hosted-evidence) completed the
reviewer journey. The earlier local rehearsal and preflight are retained below.

2026-12-15 · Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`.
Clean index, 37 modified and 49 untracked files including the PR guides, caller,
workflows, source, tests and plans. All 103 files under .github, scripts, src
and tests matched candidate `b4acc2ffd7897ed91b59d51ae9af6bf3b20c8c2e`.
Only the three review pins differed from engine and publisher
`203f3670c294f215fce90afff9a01816b63616e5`. The caller matched after build
substitution. Scope covers the PR reference, dispatch and read-only summary.

### Local implementation and evidence

The local range `b4acc2f..17d7811` on `codex/release-candidate/session20`
adds the [decision reader](../../src/undertow/decision.py), publication and
feedback changes, Actions result binding, shared receipt logic, caller and
two callees, build notes, distribution checks and [decision tests](../../tests/test_decision.py).
Engine `7637c99610a8469694fb19180fd6d06520240240` supplies the code and templates.
Candidate `17d7811dab5700572c585a149ead189273af16da` pins both workflows to it.
The generated caller matches this checkout byte for byte. All four files in
the local clean build passed manifest checks. Main and the index stayed in
place. The final caller pins, guides, [ADR 0018](../adr/0018-decision-preview.md),
roadmap, handoff and [local evidence](20-local-evidence.json) are separate
checkout edits. The legacy callee and Session 19 records are unchanged.

The first two-finding test failed with zero references instead of two.
Copied the second reference for `fee(true)`, advanced the synthetic head
from `e4c838c` to `0635c75` and repeated review. Numeric zero, boolean false
and the full Python ID recurred. The old choice failed at the PR head check.
Rehashed changes to the settings digest or repeat count initially passed.
The new group binding refused both. The test also rejects reordered cases
and a changed observation.

The isolated preview step accepted base and head against the original
second finding. Skip selected nothing. Wrong ref and moved head exited 1.
The local transport saw only GET requests. Only summary files were written.
The tests also cover empty or malformed input, closed and fork PRs, lost
authority, competing attempts, stale or unrelated workflows, duplicate IDs,
expired and substituted uploads, late changes, native selection and report-only
command and HTTP findings. PR review retains its existing eager exports.

### Checks on 2026-12-15

Python 3.12.13 with the pinned dependencies ran 335 tests in 361.452 s,
up from 323. Zero skips and no unexpected failures. The historical expected
failures remain `test_configuration_table_threshold` and
`test_threshold_assigned_inside_helper`.

- Passed 12 decision tests, 21 comment tests, six distribution checks,
  24 automatic and archive tests, 23 setup checks, 53 focused replay tests
  and 10 reliability checks.
- Passed 29 adapter, 13 Python, six coordinator, 22 command (including all
  three fixtures) and 24 HTTP tests. Six shared checks passed for each of
  Python, command and HTTP.
- Node 24.24.0 and 26.9.0 with clean TypeScript 5.9.3 installs each passed
  42 native, six shared, nine planner and 40 installed checks.
- All five replay examples passed 21 existing tests per side in total.
  Four base and one head expectation verified. In the separate discovery
  corpus, automatic cases found 11/15 changes and reviewed cases found
  15/15. All three unchanged controls matched.
- Actionlint 1.7.12, source archive links, public content, candidate and
  working tree whitespace checks passed.

### Hosted prerequisite

**Initial preflight.** Read-only inspection found only
`behavior-replay.yml` on Showcase main at `cd80503d80d527272d74e19c7f227beec22fb520`.
There was no authorized disposable consumer with this caller on its default
branch. Prior authorization did not extend to this work. Neither the
candidate nor a consumer was pushed. No GitHub form, grants, run URLs,
attempts, times, conclusions or decision side effects were observed for
Session 20. No alternate account was used. The fork exercise remains
deferred under [ADR 0017](../adr/0017-hosted-fork-validation.md).

### Hosted evidence

2026-12-15 · Resumed on the same main revision with a clean index, 37 modified
and 53 untracked files, including the caller pins, guides, handoff and local
evidence. All 105 files under `.github`, `scripts`, `src` and `tests` matched
the candidate. Confirmed the two-commit range and rebuilt it from a clean
full-history clone. With explicit approval, pushed only the candidate branch
in Undertow and used a new private consumer for one synthetic draft PR.

The [dry run](https://github.com/alpercandemir/undertow/actions/runs/49511216036/attempts/1)
passed all five CI jobs and the candidate build. Publication skipped. Verified
the ZIP digest against GitHub and all four files against the manifest. The
manifest and files matched the clean local build byte for byte. The one
generated caller was identical on the default branch and both PR heads.
The [hosted record](20-hosted-evidence.json) includes pins, digests, form
labels, elapsed times and job grants. Private run and attempt links, commits,
uploads, timestamps, comment bodies and before/after snapshots stay in ignored
storage. The [local record](20-local-evidence.json) is unchanged.

Both reviews confirmed two differences in `price.py`. A writer followed
**Run workflow** from the comment and used the second reference for
`fee(true)` (`auto_2`) in five fresh GitHub form submissions. No terminal,
archive, additional workflow, app or key was needed to choose. Both selections
showed the reviewer, UTC time, PR branch, input, typed outcomes, target,
merge base, head, attempt, upload, plan, receipt and finding.

| Submission | GitHub conclusion | Summary |
| --- | --- | --- |
| Default branch, `base` | Success | Selected number 0. Keeping it may require a PR fix. |
| Default branch, `head` | Success | Selected boolean false. |
| Unchanged `skip` default | Success | No decision. |
| PR branch, `base` | Failure | Refused before checkout. Run on the default branch. |
| Default branch, `base` with the original reference after a push | Failure | Refused at the current PR head check. |

The follow-up commit added only a note. Both IDs and observations recurred.
The publisher updated its original comment with new references. The saved
second-row reference failed as required. Only automatic reviews
verified all four test options and uploaded the two archives per run.
Each dispatch ran only the preview or refusal job. Before and after each,
branch tips, PR commits, comments and their body digests, existing jobs and
artifacts matched. No test generation, verification, comment, branch write
or future approval came from a decision.

### Resume checks and scope

The new local Python 3.12.13 run took 395.326 seconds for 335 tests with
zero skips and the same two expected failures. All focused checks above
passed again, including the stale-head and fork guards. Both local Node
majors passed 42 native, six shared, nine planner and 40 installed tests each.
All five replay examples and the discovery corpus reproduced the earlier
results. Actionlint 1.7.12, public content and whitespace checks passed.

GitHub's general CI job counted 335 tests with 48 optional Node skips and
two expected failures. Separate Node 24.22.3 and 26.13.1 jobs passed the
native, shared, planner and installed checks. CI warned about the older
checkout action's Node 20 runtime. No authorized read-only account was
available, so loss of write access remains a local check. Real fork testing
remains deferred under ADR 0017.

Resume edits cover this plan, the hosted record, roadmap, README, PR and
team guides, release notes and the observed permission in SECURITY and
ADR 0018. No runtime, workflow or pin changed. Main, the index, Showcase
and existing default branches stayed in place. Session 21 is ready for a
separate session. A preview cannot authorize a later commit.
