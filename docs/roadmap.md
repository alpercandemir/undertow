# Undertow roadmap

**2026-12-15 · Session 23 complete.** [Release assessment](../evaluation/release-validation-2026-12-15.md) · [Current PR guide](pull-requests.md) · [Actions design](adr/0012-actions-lifecycle.md) · [Migration](actions-migration.md) · [Sessions](sessions.md) · [Architecture](architecture.md) · [Glossary](../GLOSSARY.md)

Help reviewers answer two questions on a pull request. What changed for callers? Which behavior should the project protect with a test?

## The planned review

| Stage | What a team does | What Undertow must demonstrate |
| --- | --- | --- |
| Install | Add one versioned workflow file | GitHub prepares tools and isolates dependencies without a local install. |
| Discover | Open a trusted internal PR | Find supported changes without configuration and add reviewed cases when present. |
| Compare | Inspect the inputs and coverage | Reproduce each difference on both exact revisions and in isolation. |
| Review | Read the PR check and one updated comment when needed | Distinguish a finding, a match, a gap and no eligible target. |
| Decide | Copy a finding reference into the Actions form and choose original or changed behavior | Bind the decision to a current PR and exact evidence. Without a choice, stop at the report. |
| Protect | Review the new test commit on the same branch | Verify just the chosen expectation. Leave application code and existing files alone. |
| Release | Approve a candidate in GitHub | Produce versioned workflows, compatibility evidence and generated release notes. |
| Validate | Review the showcase and external pilot | Measure usefulness, coverage, latency and manual effort separately. |

**Current boundary.** The [one-file preview](pull-requests.md#set-up-once) discovers supported changes and accepts an optional reviewed target scenario. [Showcase #10](plans/16-actions-distribution.md#hosted-evidence) exercised the original review, the external workflows and rollback. [Showcase #11–15](plans/17-project-setup.md#hosted-evidence) exercised isolated dependency setup and two unavailable environments. Those historical jobs prepared both downloads. [Showcase #16–23](plans/18-automatic-discovery.md#hosted-evidence) exercised automatic and mixed plans. [Session 19](plans/19-pr-feedback.md) adds advisory feedback.

[Session 20](plans/20-review-decision.md#hosted-evidence) validated the decision form on a private synthetic PR. Both choices and skip worked in GitHub. A non-default ref and a stale reference were refused. That preview ends at the summary. [Session 21](plans/21-test-commit.md#hosted-acceptance) verified one test per fresh choice on GitHub. The writer added only that file to each PR branch. The project suite needed a separate run on both commits. Keeping base required an author fix.

## Readiness decision

The [independent audit](../evaluation/audit-2026-12-14.md) led to [three high-severity fixes](../evaluation/audit-fixes-2026-12-14.md), [four medium-severity fixes](../evaluation/audit-medium-2026-12-14.md) and [three low-severity fixes](../evaluation/audit-low-2026-12-14.md). The configured rehearsals use synthetic projects. Broader validation and the adoption decision remain open.

**Continue evaluation. Defer a prerelease proposal and keep v1.0 on hold.**
The [Session 23 assessment](../evaluation/release-validation-2026-12-15.md)
extends the [earlier local assessment](../evaluation/readiness-2026-12-14.md).
The [candidate](release-notes.md#session-23-candidate) passed hosted CI
and its dry run. Nine private synthetic PRs exercised both choices, skip,
project CI, recovery and rollback. Before proposing a prerelease, carry the
feedback clarification into the distribution, observe independent newcomer
setup and recheck the exact proposed build. No publication is approved.

Adoption remains open with 0/2 external projects and 0/10 external reviews recorded. Enroll two maintainers before their next five qualifying reviews each. Reassess linked actions, voluntary requests and effort after those ten slots. The Actions product direction is accepted. Keep the original pilot enrollment, fixed inputs and scoring separate from automatic runs, internal exporter decisions and Java/Kotlin demand.

## Implementation queue

Session 19 is complete under the [revised scope](adr/0017-hosted-fork-validation.md). Keep the [real fork PR check](release-notes.md#post-release-fork-validation) open until after merge, push and release. A completed plan does not authorize publication.

| Session | Milestone | Plan | Requires | Status |
| --- | --- | --- | --- | --- |
| 15 | Plan | [Actions architecture and migration](plans/15-actions-transition.md) | 14 | Done |
| 16 | Install | [One caller and versioned distribution](plans/16-actions-distribution.md) | 15 | Done |
| 17 | Install | [Detect projects and prepare dependencies](plans/17-project-setup.md) | 16 | Done |
| 18 | Discover and compare | [Automatic and configured cases](plans/18-automatic-discovery.md) | 17 | Done |
| 19 | Review | [PR feedback and coverage](plans/19-pr-feedback.md) | 18 | Done |
| 20 | Decide | [Choose a finding in Actions](plans/20-review-decision.md) | 19 | Done |
| 21 | Protect | [Verify and commit one test](plans/21-test-commit.md) | 20 | Done |
| 22 | Validate | [Performance, security and recovery](plans/22-actions-reliability.md) | 21 | Done |
| 23 | Release and validate | [Showcase, pilot and release decision](plans/23-release-validation.md) | 22 | Done |

Session 23 completes the planned queue. The [handoff](plans/23-release-validation.md#handoff)
records what remains open. No release or pilot authorization carries forward.

### Completed foundations

| Session | Milestone | Plan | Requires | Status |
| --- | --- | --- | --- | --- |
| 00 | Planning | [Decisions and session workflow](sessions.md) | — | Done |
| 01 | v0.6 | [Case outcomes and coverage · UT-001–002](plans/01-case-coverage.md) | 00 | Done |
| 02 | v0.6 | [Exceptions and pristine isolation · UT-003–004](plans/02-exceptions-isolation.md) | 01 | Done |
| 03 | v0.6 | [Multiple findings and report versions · UT-005–006](plans/03-findings-reports.md) | 02 | Done |
| 04 | v0.6 | [Reliability checks and documentation · UT-007–008](plans/04-reliability-checks.md) | 03 | Done |
| 05 | v0.7 | [Domain model and adapter contract · UT-009–010](plans/05-adapter-contract.md) | 04 | Done |
| 06 | v0.7 | [Extract the engine and Python adapter](plans/06-python-adapter.md) | 05 | Done |
| 07 | v0.8 | [Configuration and command replay](plans/07-command-replay.md) | 06 | Done |
| 08 | v0.9 | [JavaScript and TypeScript replay](plans/08-javascript-replay.md) | 07 | Done |
| 09 | v0.9 | [Verified native test export](plans/09-native-export.md) | 08 | Done |
| 10 | HTTP | [Local HTTP scenarios](plans/10-http-replay.md) | 07 | Done |
| 11 | Onboarding | [Installable CLI and first review](plans/11-developer-experience.md) | 09, 10 | Done |
| 12 | v1.0 readiness | [Validation and stabilization](plans/12-stabilization.md) | 11 | Done |
| 13 | Onboarding | [Local and pull request reviews](plans/13-pr-onboarding.md) | 11 | Done |
| 14 | Onboarding | [One GitHub Actions review](plans/14-actions-review.md) | 13 | Done |

UT numbers are planning references. Use session numbers even when issue trackers differ.

### Selecting work

Resume the lowest numbered **In progress** session first. Otherwise take the lowest numbered **Ready** row. A **Pending** row becomes Ready when all prerequisites are Done and present here. Refresh stale statuses from the checked-out evidence. Follow the dependency column and the [Actions checks](sessions.md#actions-sessions). The default order is numeric.

A **Blocked** row needs a specific reason and resume condition in its plan. A **Done** row has satisfied the plan's acceptance checks with evidence. Sessions 00–14 recorded local completion. For 16–23 retain the hosted evidence required by each plan before marking it Done. If the checkout lacks required changes, identify the missing prerequisite rather than duplicating work.

## Decisions in force

| Record | Direction |
| --- | --- |
| [0001 · Core](adr/0001-language-independent-core.md) | Retain Python, separate shared behavior from adapters, add universal command replay. |
| [0002 · Protocol](adr/0002-adapter-protocol.md) | Versioned JSON, third-party integrations and explicit levels of capability. |
| [0003 · Configuration](adr/0003-project-configuration.md) | Use the schema for explicit scenarios. The Actions plan also works without this file. |
| [0004 · Repository](adr/0004-monorepo.md) | Develop official adapters and shared contracts together. |
| [0005 · Languages](adr/0005-native-runtime-order.md) | Keep JavaScript and TypeScript alongside Python. Evaluate Java and Kotlin after adoption evidence. |
| [0006 · Adapter messages](adr/0006-adapter-frames.md) | Use one request and response file per call, correlate ordered outcomes and bind proofs to the draft. |
| [0007 · Native tests](adr/0007-native-test-runner.md) | Verify standalone node:test files on Node 24 and 26 against source or clean TypeScript builds. |
| [0008 · Local HTTP](adr/0008-local-http-listener.md) | Pass a bound loopback listener and fresh storage to each service. Compare complete request sequences. |
| [0009 · Installed review](adr/0009-installed-review.md) | Bind saved reports to the effective settings and commit pair before verified export. |
| [0010 · Input identity](adr/0010-ordered-input-identity.md) | Bind nested key order for native arguments and HTTP JSON payloads. |
| [0011 · Historical baseline](adr/0011-actions-review.md) | The legacy callee retains eager export. |
| [0012 · GitHub Actions](adr/0012-actions-lifecycle.md) | One versioned caller, automatic comparison, optional scenarios and PR feedback. |
| [0013 · Test adoption](adr/0013-test-adoption.md) | Explicit choice, read-only verification and a separate guarded test commit. |
| [0014 · Revision environments](adr/0014-revision-environments.md) | Inspect committed manifests, isolate package trees and bind preparation evidence to the comparison. |
| [0015 · Automatic plans](adr/0015-automatic-plans.md) | Index ordered scenarios, settings, provenance and receipts independently of report versions. |
| [0016 · PR feedback](adr/0016-pr-feedback.md) | Check the current run and reconcile a single comment using publisher job records. |
| [0017 · Hosted fork validation](adr/0017-hosted-fork-validation.md) | Exercise a real fork PR after release. Keep the guards and local tests in place. |
| [0018 · Decision preview](adr/0018-decision-preview.md) | Require an authorized dispatch and one current finding from the original upload. Earlier previews confer no approval. |
| [0019 · Selected test](adr/0019-selected-test-commit.md) | Check the proposed location and both proofs before one conditional addition. |
| [0020 · Actions deadlines](adr/0020-actions-deadlines.md) | Budget both jobs together and retain explicit gaps without authorizing a write. |

Use test-driven development, small PRs and independent reviews. Prefer deterministic, editable suggestions during onboarding. Postpone browser and mobile testing, model-generated probes, a hosted dashboard, blocking every PR and a coordinator rewrite.

## First comparison

The [Session 23 walkthrough](../evaluation/release-validation-2026-12-15.md#timing)
reached its first comparable input about 96 seconds after opening the
guide. The caller, signed-in GitHub session and initial synthetic project
were ready. Independent newcomer time remains unknown.

The [Session 22 trial](../evaluation/actions-reliability-2026-12-15.md#github-timing)
measured 20 hosted reviews. All 12 normal runs had visible feedback within
43 seconds and completed within 45 seconds of runner start. The longest
normal wait from PR creation was 52 seconds. All four slow batches left
three inputs unavailable each. See the [measurement rules](plans/22-actions-reliability.md)
and [limits across jobs](adr/0020-actions-deadlines.md). The local numbers below exclude downloading Undertow and cannot establish hosted performance.

The [stock demo](installation.md#first-review) reached 6/6 comparable inputs and one confirmed finding in 8.18 seconds, including the local build and installation. Verification finished at 9.07 seconds. The [Session 11 baseline](plans/11-developer-experience.md#timed-onboarding) was 7.72 and 8.31 seconds. Both [scripted macOS measurements](../evaluation/readiness-2026-12-14.md#onboarding) exclude acquiring prerequisites and human reading and decision time.

## Why reliability comes first

The [Session 18 corpus](plans/18-automatic-discovery.md#discovery-measurements) found differences on 11 of 15 synthetic changes automatically. Hand-picked witnesses covered all 15. The new planner found no eligible target in the historical rerun.

In the [historical trial](../evaluation/benchmark.md#runtime-product-value-after-passing-tests), automatic discovery found no eligible targets in 21 comparisons. Reused probes produced five differences. One added material evidence beyond the PR description and tests. The labels were known in advance. Treat that as retrospective evidence and measure whether a live reviewer would use Undertow again.

Session 00 reproduced a skipped exception change and a finding dependent on a file from an earlier case. Sessions 01–02 contain both reproductions. The [five synthetic examples](../evaluation/replay-examples/README.md) and [HTTPX export](../evaluation/results/httpx-query-params/verification.json) provide positive controls.

## Pilot running alongside engineering

Start collecting evidence as soon as eligible reviews occur. Use the [external maintainer protocol](../evaluation/maintainer-replay-pilot.md) for two projects and the [internal exporter pilot](../evaluation/pytest-export-pilot.md) separately. Keep their enrollment rules, fixed inputs and denominators intact. Record setup, review and upkeep minutes, the planned action before replay, unavailable runs, linked follow-through and who asked for another run. Avoid recording private project details here.

| Question | Target for the readiness review |
| --- | --- |
| Does replay change real reviews? | 10 external reviews across 2 projects, at least 2 with a linked change in action and at least 1 maintainer requesting another run voluntarily. |
| Can a newcomer get a result? | Under 5 minutes from starting the documented setup to the first comparable result on a supported example. Report environment and prerequisite time. |
| Is the feature useful across ecosystems? | Python and JS/TS native support plus command replay demonstrated in 3 ecosystems. |
| Can reviewers trust what they see? | Every attempted case accounted for. Every final verified export backed by both required outcomes. |

Report missing measurements as unknown. An incomplete pilot leaves the adoption decision open. [Session 12](plans/12-stabilization.md) records the evidence and any reasons to delay release or expansion.
