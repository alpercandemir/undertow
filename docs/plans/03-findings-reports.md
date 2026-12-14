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

- [ ] Both findings appear in input order with distinct IDs. Reruns preserve IDs. A cap explains remaining work and a rejected candidate consumes no finding slot.
- [ ] Selecting the later case verifies only that case. Unknown or ambiguous IDs, stale probes and invalid limits leave no verified file.
- [ ] Old and new reports have reader fixtures. Unsupported versions give a useful diagnostic. Existing numeric and named single-finding workflows still pass.

Run the common checks, validate both report fixtures and include the two selected outcomes in the handoff. Batch export can wait.

## Handoff

Add dated evidence here when work begins.
