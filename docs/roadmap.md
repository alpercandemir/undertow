# Undertow roadmap

**Session 00 completed on 2026-12-14.** This is the implementation queue. [Start a session](sessions.md) · [Project instructions](../AGENTS.md) · [Current architecture](architecture.md) · [Glossary](../GLOSSARY.md)

Help maintainers of libraries, command-line tools and backend services see what changed for callers after tests pass. Let them keep the behavior they choose through a verified regression test wherever the adapter supports it.

## Implementation queue

The status column is the single source of progress. Session 00 covers planning. The remaining rows describe future work. Versions group deliverables and do not imply releases or dates.

| Session | Milestone | Plan | Requires | Status |
| --- | --- | --- | --- | --- |
| 00 | Planning | [Decisions and session workflow](sessions.md) | — | Done |
| 01 | v0.6 | [Case outcomes and coverage · UT-001–002](plans/01-case-coverage.md) | 00 | Ready |
| 02 | v0.6 | [Exceptions and pristine isolation · UT-003–004](plans/02-exceptions-isolation.md) | 01 | Pending |
| 03 | v0.6 | [Multiple findings and report versions · UT-005–006](plans/03-findings-reports.md) | 02 | Pending |
| 04 | v0.6 | [Reliability checks and documentation · UT-007–008](plans/04-reliability-checks.md) | 03 | Pending |
| 05 | v0.7 | [Domain model and adapter contract · UT-009–010](plans/05-adapter-contract.md) | 04 | Pending |
| 06 | v0.7 | [Extract the engine and Python adapter](plans/06-python-adapter.md) | 05 | Pending |
| 07 | v0.8 | [Configuration and command replay](plans/07-command-replay.md) | 06 | Pending |
| 08 | v0.9 | [JavaScript and TypeScript replay](plans/08-javascript-replay.md) | 07 | Pending |
| 09 | v0.9 | [Verified native test export](plans/09-native-export.md) | 08 | Pending |
| 10 | HTTP | [Local HTTP scenarios](plans/10-http-replay.md) | 07 | Pending |
| 11 | Onboarding | [Installable CLI and first review](plans/11-developer-experience.md) | 09, 10 | Pending |
| 12 | v1.0 readiness | [Validation and stabilization](plans/12-stabilization.md) | 11 | Pending |

UT numbers are planning references. Use session numbers even when issue trackers differ.

### Selecting work

Resume the lowest numbered **In progress** session first. Otherwise take the lowest numbered **Ready** row. A **Pending** row becomes Ready when all prerequisites are Done and present here. Refresh stale statuses from the checked-out evidence. Session 10 can proceed after 07 even if 08 or 09 is blocked. The default order is numeric.

A **Blocked** row needs a specific reason and resume condition in its plan. A **Done** row has satisfied the plan's acceptance checks with evidence. Completion records local implementation, independent of publication or merge. If the checkout lacks required changes, identify the missing prerequisite rather than duplicating work.

## Decisions in force

| Record | Direction |
| --- | --- |
| [0001 · Core](adr/0001-language-independent-core.md) | Retain Python, separate shared behavior from adapters, add universal command replay. |
| [0002 · Protocol](adr/0002-adapter-protocol.md) | Versioned JSON, third-party integrations and explicit levels of capability. |
| [0003 · Configuration](adr/0003-project-configuration.md) | Use `undertow.yml` with JSON Schema. |
| [0004 · Repository](adr/0004-monorepo.md) | Develop official adapters and shared contracts together. |
| [0005 · Languages](adr/0005-native-runtime-order.md) | Add JavaScript and TypeScript next. Evaluate Java and Kotlin after adoption evidence. |

Use test-driven development, small PRs and independent reviews. Prefer deterministic, editable suggestions during onboarding. Postpone browser and mobile testing, model-generated probes, a hosted dashboard, blocking every PR and a coordinator rewrite.

## Why reliability comes first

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
