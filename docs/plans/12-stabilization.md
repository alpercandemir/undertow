# Session 12 · Validation and v1.0 readiness

> **Transition note · 2026-12-15** — The original release hold and pilot evidence remain intact. [Session 23](23-release-validation.md) requires a new hosted assessment for Actions.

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

- [x] The linked readiness report identifies the candidate and maps each target to measured evidence, a failed check or an explicit unknown.
- [x] The technical matrix includes positive and negative verification controls, coverage totals, a timed onboarding attempt and a reproducible list of remaining issues.
- [x] The adoption assessment gives actual denominators and linked actions where available. Missing live data leaves the adoption decision open, with a follow-up condition.
- [x] The roadmap records the recommendation, outstanding risks and next decision. A finished assessment does not itself authorize a release.

Run the common checks and all commands accumulated in 05–11. Do not manufacture pilot data, publish artifacts or create a release as part of this assessment.

## Handoff

2026-12-14 · Started independent validation at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 38 modified and 101 untracked paths including earlier roadmap edits. Preserved a copy. Scope covers the installed first review, technical checks, stabilization and separate adoption assessment.

2026-12-14 · **Assessment completed locally.** [Readiness report, reproduction and exact hashes](../../evaluation/readiness-2026-12-14.md) · [Decision](../roadmap.md#readiness-decision). Compared with the saved start, changed README, architecture, installation, behavior guide, this plan, roadmap, the package Git, onboarding, evidence, command config, Python CLI and verification and JavaScript CLI files, plus installed_cli and behavior, command and JavaScript configuration tests. Added the report. The diff against HEAD includes 01–11. All 420 original paths remain, 403 byte-identical. Historical results and frozen pilot inputs stayed unchanged.

- The first clean README run compared 6/6 in 8.16 s and verified at 8.82 s. A head-only setup assertion was rejected. The first failing regression hid a typed change through a local Git replacement. The fixed replay observed the committed false. Exact discovery also rejects tag object IDs. Added checks for draft rewrites, native version and typed case mismatches, configuration diagnostics, archive filter availability and native timeout help.
- Final [onboarding](../../evaluation/readiness-2026-12-14.md#onboarding) reached the finding at 8.18 s and verified at 9.07 s. All nine selected tests passed on the chosen revision and failed at their own assertion with the opposite observation. The [technical matrix](../../evaluation/readiness-2026-12-14.md#technical-validation-matrix) covers 67 comparable attempts, 36 unevaluated cases, unavailable controls, the five examples, contracts and migration.
- macOS and Debian arm64 each ran 242 tests, zero skips, only the two expected historical threshold failures. Focused Python 51, reliability 10, protocol 27, coordinator 4, Python adapter 12, command 22 and HTTP 21 passed. Native 41 on both Node majors, six shared checks per adapter invocation and 24 installed checks per tested combination passed. Public check (421 files), Gitleaks and diff checks passed.
- **Delay v1.0.** No hosted CI evidence for this working tree. Recheck a reviewed commit and its hosted artifacts. Both pilot logs have 0/10 qualifying reviews. Enroll two external projects and measure the next five qualifying reviews each before deciding adoption. Human setup time remains unknown. No release authorized and no further implementation session queued.
