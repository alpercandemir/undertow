# Session 15 · Actions architecture and migration

Requires [Session 14](14-actions-review.md). This session records the product
decisions, migration and implementation plans. It changes documentation only.
[Queue](../roadmap.md#implementation-queue) · [Lifecycle](../adr/0012-actions-lifecycle.md)
· [Adoption](../adr/0013-test-adoption.md)

## First failing example

Follow the payment change from installation to a test in the PR. The previous
roadmap ended at Session 14. The caller example in this checkout requires a separate
workflow and scenario. The read-only workflow prepares both sides before a
decision and ends with a download. It has no form or commit step. A planning
check for Sessions 15–23 failed on the missing rows.

## Entry points

| Existing surface | Transition | What must survive |
| --- | --- | --- |
| [PR example](../examples/undertow-pr.yml) and [local callee](../../.github/workflows/undertow.yml) | Replace the copied callee with a versioned external call in 16. Activate selection in 20 and writes in 21. | One caller file, the exact PR head and a reversible upgrade |
| [Installed command](../installation.md) and checkout scripts | Keep internal to runners, adapter development and diagnostic reproduction | Wheel, schemas, versioned reports, receipts and independent proof checks |
| [Root scenarios](../adr/0003-project-configuration.md) | Retain explicit inputs and merge with automatic plans in 18 | Target-controlled settings and typed input identity |
| [Manual Python Action](../examples/behavior-replay.yml) | Retire as a team entry point. Keep the original contract under test until migration is proven. | Historical reports, fixtures and consumers |
| [PR comment code](../../actions/replay-comment/) | Reuse validated rendering and update behavior in 19 | Ownership checks and typed differences |
| [Source review](../change-review.md) and [pytest replay](../test-replay.md) | Isolate as historical tools. Remove from product onboarding. | Pinned Git objects, audit evidence and frozen pilots |
| [Dual exports](../adr/0011-actions-review.md) | Replace with one selected test on demand in 20–21 | Two independent proofs for the selected expectation |

## Work in order

1. Document the single review journey and status of each capability. Keep a working current setup while the replacement is under development.
2. Amend earlier decisions and plans with dated transition notes. Preserve installed verification and historical results.
3. Define executable sessions with first failures, checks, hosted evidence and acceptance criteria. Carry the security boundary through every step.
4. At migration, inventory remaining consumers, test compatibility and provide rollback before removing old entry points. Preserve frozen paths or versioned equivalents. A command remaining in a contributor guide does not create a second team workflow.

## Acceptance

- [x] The README, PR guide, team guide and architecture distinguish current downloads from the planned decision and commit.
- [x] The roadmap identifies one next session. Sessions 16–23 specify dependencies, negative controls, hosted checks and a handoff.
- [x] The release, security and contributor guides preserve explicit approval, isolated execution, no writes without a choice and the existing stable hold.
- [x] Existing code, workflow files, version tags, pilot inputs and historical evidence remain unchanged by this planning session.

## Handoff

2026-12-15 · Started at `6400abe` with Session 14 changes already present in
the README, guides, roadmap, caller, installed tests, reusable workflow,
ADR 0011, plan and release draft. The local planning diff covers Markdown
only. It adds ADRs 0012–0013 and plans 15–23, annotates earlier records and
updates the public guides and delivery queue.

The initial queue check failed on the missing sessions. The follow-up check
confirmed the dependencies, status, acceptance and hosted checks for 15–23.
The focused suite passed 53 tests. The full suite ran 255 with two known
expected failures and no skips. All five examples passed 21 existing tests
on each side. Four verified base and one verified head. The source archive
built and its documentation link test passed. Local links and anchors,
public content and whitespace checks passed.

Next is [Session 16](16-actions-distribution.md). Verify the Session 14 files
are present in the reviewed SHA before the first hosted rehearsal. No new
GitHub run, tag, commit to a consumer branch or release took place here.
