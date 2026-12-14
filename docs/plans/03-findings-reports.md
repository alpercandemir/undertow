# Session 03 · Multiple findings and versioned evidence

**Requires 02.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-005 and UT-006 · [Protocol decision](../adr/0002-adapter-protocol.md) · [Saved v1 report](../../evaluation/results/httpx-query-params/report.json) · [Session 02](02-exceptions-isolation.md)

Let a reviewer select a later confirmed difference without losing earlier evidence. Follow the single-finding unpacking in `review.py` and the existing fingerprint and `--finding` support in `discover.py` and `write_test.py`. Inspect the Action, example runner and evaluation readers before changing the producer.

## First failing example

Use named cases where the first changes a JSON value, the second stays equal, and the third changes exception type. Request two findings. Select only the third case by its evidence ID. Verify against the third case's outcomes, including when the first case would pass on the opposite side.

## Work in order

1. Pin a v1 reader test with the saved report and [matching probe](../../evaluation/probes/httpx_query_params.py). Draft generation from it must still work. Document the next report version and schema, including case coverage, finding identity, revision and scenario provenance. Reject unknown major versions clearly.
2. Add a bounded positive `--max-findings` option. Preserve legacy default behavior of one finding per target. Define limit scope, ordering, deadline behavior and accounting for unconfirmed inputs. Keep IDs deterministic and independent of presentation order.
3. Update CLI selection, verifier and summaries together. Prompt for a choice interactively. Require an unambiguous selection for scripted export. Support report-only runs. Never silently save the wrong case.
4. Exercise consumers of `report.json`, especially the Action status and `evaluation/replay-examples/run.py`. Keep recorded evaluation outputs intact.

## Acceptance

- [x] Both findings appear in input order with distinct IDs. Reruns preserve IDs. A cap explains remaining work and a rejected candidate consumes no finding slot.
- [x] Selecting the later case verifies only that case. Unknown or ambiguous IDs, stale probes and invalid limits leave no verified file.
- [x] Old and new reports have reader fixtures. Unsupported versions give a useful diagnostic. Existing numeric and named single-finding workflows still pass.

Run the common checks, validate both report fixtures and include the two selected outcomes in the handoff. Batch export can wait.

## Handoff

2026-12-14 · Started UT-005–006 at `e5d4f74` with all ten unstaged paths from Sessions 01–02 present. Verified case accounting, exception comparison, fresh worker copies and per-side verification in the checkout. Scope covers report compatibility, bounded discovery, selection and verification of one finding, and report consumers.

2026-12-14 · Completed locally. The diff from `e5d4f74` includes Sessions 01–02. This session changed `actions/behavior-replay/{discover,review,write_test}.py`, `actions/replay-comment/publish.py`, `tests/test_{behavior_replay,replay_comment}.py`, `docs/{architecture,behavior-replay,roadmap}.md` and this plan. Include the new [v2 fixture](../../tests/data/behavior-v2.json) in review.

- Initially the three-case review rejected `--max-findings 2` with exit 2. On `771c85e` → `21f9549` it now compares all three cases. Stock changes from numeric zero to false, the null control stays equal and `probe(-1)` raises ValueError → TypeError. Repeated reports were byte-identical. JSON, Markdown and terminal listed `9f0d1a80…` then `4a8112c9…`.
- Selected the second full ID and inspected both tests, verification records and logs. Keeping base gave ValueError, base pass and head assertion failure. Keeping head gave TypeError, base assertion failure and head pass. On `3088485` → `10becff` the first draft for head passed only on base under pytest. The selected exception still verified only on head.
- The [per-target cap](../behavior-replay.md#review-more-than-one-difference) defaults to one. A rejected marker between two findings left both slots usable and one later input unevaluated. Report-only and interactive review passed. Missing, unknown, repeated or ambiguous selections, stale probes (including an edit at the prompt) and invalid limits saved no verified test.
- The saved v1 HTTPX draft matched byte for byte. The v2 reader selected by ID after reordering. Both exporter and comment reader rejected version 99. The local Action replay step exposed `observed_difference`, the default first ID and matching summary. No hosted publication ran.
- Python 3.12.13 and pytest 8.3.5 ran 48 focused tests and 101 total with the same two expected source-review failures as the 85-test baseline and no skips. All five examples retained their v1 observations and verified the intended side. Public content (320 files) and `git diff --check` passed. Historical evidence is unchanged.
- Export remains one finding per run. The shared deadline can leave cases unevaluated. [Session 04](04-reliability-checks.md) is ready.
