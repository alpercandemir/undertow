# Undertow release assessment · 15 December 2026

**Continue evaluation. Defer the prerelease proposal and keep v1.0 on hold.**
A reviewer completed the trusted internal GitHub workflow for both choices
and left a third question open. A separate project suite caught the requested
fix. The external pilot has no enrolled projects, and an independent
newcomer's setup time is unknown. Before proposing a prerelease, reconcile
the partial-coverage guidance below, observe an independent first use and
repeat affected checks on the exact proposed commit. Decide stable adoption
after the prospective reviews. No release is authorized.

[Hosted measurements](../docs/plans/23-hosted-evidence.json) ·
[Local checks](../docs/plans/23-local-evidence.json) ·
[Candidate notes](../docs/release-notes.md#session-23-candidate) ·
[Migration](../docs/actions-migration.md#tested-transition)

## Which build was tested

The [workflow commit](https://github.com/alpercandemir/undertow/commit/d298be5e9549b038e4cb4d0c8fb1b543705b411d)
is `d298be5e9549b038e4cb4d0c8fb1b543705b411d`. All eight engine references
in review and adoption select `3116da23cb3e0cde1506ce9ca4c14b148f6b5b89`.
The [change from Session 22](https://github.com/alpercandemir/undertow/compare/c6aecbfc8924cf95af2449de1502fc28dc7d3b76...d298be5e9549b038e4cb4d0c8fb1b543705b411d)
brings the separate guides, plans, decisions, discovery evaluation and
evidence into the distribution and revises generated notes. The engine,
reusable workflows and tests are unchanged.

**First gap.** The Session 22 GitHub guide required a root scenario,
used the path `.github/workflows/undertow-pr.yml` and ended at local export.
The source archive failed the caller-path check. Its template pinned the
Session 20 preview. Its standalone caller was correct. The notes lacked
the real fork disclosure. The new GitHub guide and extracted source pass
the setup check, and the generated notes include the disclosure. The
candidate's source example pins Session 22. The standalone file beside
`SHA256SUMS` pins Session 23. A maintainer supplied that file for the trial.
The local [example](../docs/examples/undertow-pr.yml) now matches it.

The release workflow was absent from default-branch main. The authorized
candidate branch push initiated [attempt 1](https://github.com/alpercandemir/undertow/actions/runs/49537684083/attempts/1)
so the consumer could call that SHA. Both approval inputs were absent.
All five CI jobs and the build succeeded in 309 seconds from run creation.
Publish skipped. Active jobs had contents and metadata read. After the trial
we checked the ZIP digest against GitHub, the manifest digest independently,
each of its four entries, notes since v0.5.0, archive guides and both caller
pins. All five files matched the clean local build. The caller matched the
consumer Git blob. The assessment, results, updated example and guide
clarification below are later checkout changes outside that artifact.

## GitHub walkthrough

One new private synthetic repository, nine internal draft PRs, 36 Actions
runs, all attempt one. The private ledger links each PR, target, merge base,
head, run, job, comment revision, test diff, CI result and artifact digest.
Only aggregates are disclosed here. The fixture author provisioned source,
two tests, a separate payment workflow, branches, PRs and subsequent edits.
An evaluator read Git, API records, logs and archives independently.
No reviewer used a CLI, local install, downloaded test, extra account or
API dispatch. Undertow changed no application file.

1. In signed-in Chrome, a writer opened the pinned guide and used **Code →
   Add file → Create new file** on the clean consumer. They pasted the
   generated caller at `.github/workflows/undertow.yml` and used **Commit
   changes** on the consumer's default branch. No root scenario or project
   packages were present. The corrected setup worked on the first try.
2. The first PR changed `fee(amount: int)` from `amount >= 100` to
   `amount > 100`. The existing controls passed. The comment and **Run
   evidence → Summary** showed one difference at 100, from 0 to 5. The
   plan confirmed 99 and 101 matched. A reviewer still chooses the contract.
3. The reviewer copied the complete `ut1.` reference from that row, followed
   **Run workflow**, opened **Run workflow** again, kept **Use workflow
   from** on main, pasted the reference and submitted the default `skip`.
   **adopt / verify** reported no decision. Writing skipped and the branch
   was unchanged.
4. The fixture author added a direct forwarding probe on the target. Two
   fresh PRs each compared `[100, 50, 0, false, 99, 101]` in that order.
   The first four were reviewed inputs. The first retained both sources
   and automatic ID `auto_2`. Numeric zero and boolean false stayed distinct.
   Only the two remaining automatic controls followed. Each PR had one
   current comment. Each decision used its own reference despite the same
   finding ID. The reviewer repeated the form steps, selecting `head` on
   one PR and `base` on the other.
5. On each success the reviewer followed the commit link from **adopt /
   write**. Both diffs added one 11-line file under `tests/`, with no
   deletions. At that instant the writer saw no project run. Both PRs then
   showed **2 workflows awaiting approval**. All four automatic runs had
   `action_required` and zero jobs. No approval was submitted. The reviewer
   used **Actions → Payment checks → Run workflow**, selected the individual
   PR branch and ran only that suite at each exact test commit.

| Decision | Isolated and project placement proofs | Payment CI on the new commit |
| --- | --- | --- |
| Keep head, fee 5 | Head passed twice. Base failed twice at the generated assertion with numeric 0. | 3 passed |
| Keep base, waiver 0 | Base passed twice. Head failed twice at the generated assertion with numeric 5. | 2 passed. Only the new test failed at line 9 with 5 instead of 0. |

Both proof ZIPs contained only `test.txt` and `proof.json`. Each pair bound
the same full finding ID, `test_undertow_regression`, draft digest, revision
and opposite observation. The bytes matched the independent local generation
and the new Git blob. Each commit had exactly one parent, the reviewed head,
and added a regular 100644 file only. The [writer](../src/undertow/writer.py)
conditions the addition on `expectedHeadOid`. The local race test covered a
push during the mutation. The hosted stale control submitted the old base
reference through a fresh form after delivery. It stopped at **Check current
PR head** before project execution. No writer ran, tips and feedback stayed
unchanged. These are distinct checks.

The author then changed only `payment.py` on top of the base test commit.
The automatic project run passed all three tests. Four configured inputs
matched. The two automatic neighbors disappeared with the threshold edit.
Discovery excluded the new test file because it existed on only one side.
**The comment remained** with the same ID, a partial-coverage message and
no selection. The candidate guide's unconditional quiet-on-match row failed
this check. The [clarified rule](../docs/pull-requests.md#pr-feedback)
requires complete coverage with no exclusions.

## Coverage and permissions

The 11 candidate reviews planned 38 cases. All 35 attempted cases compared,
with 26 matches and nine confirmed differences. Three unavailable cases
never reached evaluation. Totals include repeat scenarios across PRs.
There were two skipped targets, one excluded file and no automatic test
exports. The two historical-version reviews are separate controls.

| Other GitHub control | Outcome |
| --- | --- |
| JavaScript and TypeScript | Six comparable calls, four matches and a 0 to 5 change at 100 in each language. Native test placement was exercised in CI. |
| Command | Three comparisons, one output change at 50. The comment offered no selection. |
| HTTP | One create/read case, 201 then 200 on both sides. Discount changed from 0 to null. One unsupported class skipped in discovery. No selection. |
| Missing import | Review failed. All three inputs unavailable, zero attempts, coverage unknown. The comparison archive uploaded, but the selection marker step skipped and the comment offered no choice. Payment CI still passed. Removing the import updated the same diagnostic comment to a three-case review with one finding. |
| Unsupported signature | One skipped target, no planned inputs, unknown coverage, successful check and quiet publisher. |
| Upgrade | One payment finding, two matches, one comment. The [rollback](../docs/actions-migration.md#tested-transition) restored both file trees and the previous preview. |

Linux x86-64, Ubuntu 24.04, Python 3.12.16 and dependency-free project
snapshots. Native comparison and selected verification install Node 24.24.0
and locked TypeScript 5.9.3. Project CI used pytest 8.3.5. Job logs showed
contents and metadata read for execution. Verification added Actions and PR
read. Publication had contents and Actions read and PR write. The isolated
writer had Actions and PR read and contents write. All received metadata
read. Only trusted internal branches are supported. A compromised runner
or workflow author can misrepresent evidence. Comment freshness checks and
updates can race. **Real fork exclusion remains unverified** until after
release under [ADR 0017](../docs/adr/0017-hosted-fork-validation.md).

## Timing

With GitHub sign-in, synthetic source, CI and the generated caller ready,
opening the guide through caller commit took about 54 seconds. First
comparable evidence occurred at about 96.3 seconds, the first comment
within 115 seconds and browser observation at 117.7 seconds. This includes
author preparation of the PR branch. It excludes account setup, initial
fixture provisioning and waiting for a distribution. The trial used
browser automation. Independent newcomer time remains unknown.

For the first PR, seven seconds passed before run creation, then three
seconds in queue. From first job start, one case compared at 15.803 s,
feedback appeared within 34 s and the review finished at 37 s. From PR
creation the last two intervals were 44 s or less and 47 s. The engine
wall start plus its monotonic offset estimates first comparison. Comment
creation or update plus one second bounds visibility. Quiet runs have no
comment time. [Per-run data](../docs/plans/23-hosted-evidence.json) separate
setup steps, discovery, completion, failures and unknowns.

| Form submission | Queue | Verify job | Transition | Writer job | Creation to completion |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skip | 5 s | 8 s | — | — | 14 s |
| Head | 5 s | 38 s | 3 s | 28 s | 74 s |
| Base | 4 s | 30 s | 3 s | 26 s | 64 s |
| Stale | 4 s | 9 s | — | — | 14 s |

The separate head and base project dispatches took 17 and 15 seconds from
creation, including four seconds of queue each. The author fix's automatic
suite took 23 seconds. All durations exclude time deciding, checking diffs
and waiting for human approval. Approval wait is unresolved. No missing
trigger was inferred from the writer's early snapshot.

## Local and hosted checks

Use [the contributor commands](../CONTRIBUTING.md), a full clone with
v0.5.0 available, and the [local record](../docs/plans/23-local-evidence.json).
The clean commit and working checkout each ran 369 tests on Python 3.12.13
and macOS arm64. Zero skips and the two historical expected failures match
Session 22. Hosted general CI ran 369 with 50 optional Node skips and the
same expected failures. Dedicated jobs ran six shared, 42 native, nine
planning, two placement and 40 installed checks per major on local Node
24.24.0 and 26.9.0 and hosted Node 24.22.3 and 26.13.1.

- Five examples passed 21 existing tests on each side. Of 78 planned cases,
  43 compared and 35 stopped at the finding limit. Four saved tests protected
  base and one protected head. Each failed only on the opposite side.
  The offline wheel demo reached 6/6 at 2.519 s from installation start
  and verified 0 versus false by 3.475 s after 1.445 s of prerequisites.
- Python, Node and C command projects each changed only at 50. The HTTP
  sequence repeated with the same ID. JS and TS exports independently
  passed on base and failed with the recorded empty string on head.
  Automatic discovery found 11 of 15 designed changes. Reviewed witnesses
  found all 15. Three unchanged controls matched.
- The local reliability matrix accounted for 136 comparable and 12 unavailable
  cases across 20 samples, including four empty plans. Local transport tests
  cover lost replies and racing writes. Actionlint 1.7.12, sparse imports,
  archive links, local fork guards, public content and whitespace passed.
  No new regression was observed.

## Adoption decision

| Roadmap target | Evidence on 15 December |
| --- | --- |
| Two external projects and ten reviews | 0/2 enrolled projects and 0/10 prospective reviews. No opt-in issue found in the [public issue list](https://github.com/alpercandemir/undertow/issues?q=is%3Aissue). |
| Two linked action changes and one voluntary repeat requester | Zero documented for either, with zero assessed reviews. Both rates and demand remain unknown. |
| Newcomer under five minutes | Supported scripted path under two minutes with prerequisites ready. Human trial outstanding. |
| Python and JS/TS plus command replay in three ecosystems | Demonstrated on the technical matrix above. |
| All attempts accounted for and two outcomes per verified test | Satisfied for the inspected set. Gaps retained. Each delivered file reproduced the chosen pass and the opposite assertion failure at its proposed path. |

Keep the [external protocol](maintainer-replay-pilot.md) prospective. Each
of two Python projects must enroll a maintainer, public API, paths and
versioned probe before the next five trusted qualifying green PRs. A missed
slot stays in its denominator. Record intent before replay, existing
assertions, unavailable outcomes, changes and links, repeat initiator and
setup, review and upkeep minutes with the project. No enrolled missed or
unavailable slots are recorded. All ten slots remain outstanding. Effort,
intent and follow-through are unknown. Synthetic reviews, automated runs
and reminders contribute no adoption evidence.

The [internal exporter pilot](pytest-export-pilot.md) remains at 0/10.
The only later PR after #20 was [#21](https://github.com/alpercandemir/undertow/pull/21/files).
Neither registered wrapper changed. Keep the first eligible green head,
ordering, baseline and missing-assessment rules. Rechecked the fixed engine
`7f304ffb2087ee5c5db87ee3ed599f5b0c66e28e` and probe SHA-256
`7d0d2d9a8a95170cbe7d2f4fe878307d1f5a3db6f0aeddb65abf796d32f6d075`.
No internal action, voluntary repeat, missed assessment or unavailable
live review is recorded. Live effort remains unknown. No enrollment,
outreach or pilot changes were made.
