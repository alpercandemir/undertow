# Session 12 · Validation and v1.0 readiness

**Requires 11.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Roadmap targets](../roadmap.md#pilot-running-alongside-engineering) · [Language order](../adr/0005-native-runtime-order.md) · [External pilot](../../evaluation/maintainer-replay-pilot.md) · [Internal pilot](../../evaluation/pytest-export-pilot.md)

Produce a release recommendation with reproducible technical results and a separate assessment of adoption. Use the exact candidate revision, the session handoffs and the documented installation path. Create a dated readiness report under `evaluation/` and link it from the roadmap.

## First check

Recreate the onboarding path from 11 in a clean environment. Compare the exported file and its two verification outcomes with the selected evidence. Run a negative control where the opposite side fails for an unrelated reason. File or fix reproducible regressions and document any remaining blockers.

## Work in order

1. Run the regression, contract, installation, compatibility and example suites. Record versions, platform, commands, failures, skips and missing environments. Check supported configuration, protocol and report versions independently.
2. Verify both native integrations, command replay in three ecosystems and local HTTP behavior. Sample the evidence for complete case accounting. Check every final export in the validation set for both required outcomes.
3. Audit guides, migration notes, public content checks and CI results for the candidate. Describe known limitations, reproducibility and unresolved risks. Keep live evidence separate from historical results.
4. Assess the external pilot against two projects, ten reviews, two changed actions and one voluntary repeat user. Report setup and upkeep minutes, unavailable runs and missing assessments. Separate the internal pilot, synthetic controls and retrospective benchmarks. Respect the original enrollment rules.
5. Recommend release, delay or narrower scope. Identify which claims the evidence supports. Treat Java/Kotlin expansion and recurring PR automation as separate follow-up decisions.

## Acceptance

- [ ] The linked readiness report identifies the candidate and maps each target to measured evidence, a failed check or an explicit unknown.
- [ ] The technical matrix includes positive and negative verification controls, coverage totals, a timed onboarding attempt and a reproducible list of remaining issues.
- [ ] The adoption assessment gives actual denominators and linked actions where available. Missing live data leaves the adoption decision open, with a follow-up condition.
- [ ] The roadmap records the recommendation, outstanding risks and next decision. A finished assessment does not itself authorize a release.

Run the common checks and all commands accumulated in 05–11. Do not manufacture pilot data, publish artifacts or create a release as part of this assessment.

## Handoff

Add dated evidence here when work begins.
