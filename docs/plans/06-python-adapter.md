# Session 06 · Extract the coordinator and Python adapter

**Requires 05.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Core](../adr/0001-language-independent-core.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md) · [Frames](../adr/0006-adapter-frames.md) · [Contract handoff](05-adapter-contract.md)

Route the existing Python workflow through the contract from 05. Use the [current component map](../architecture.md) and the Session 04 matrix as migration controls. Inspect every reference to the action scripts, including evaluation workers and CI.

## First check

Characterize one named probe and one generated numeric probe through the current commands. Record input types, commit identities, findings, evidence IDs, selected-side results and unavailable diagnostics. Replay the same fixtures through the extracted coordinator and compare semantics, excluding temporary paths and timings.

## Work in order

1. Create importable modules under `src/undertow/` for the coordinator, Git, reports and Python adapter. Move one tested responsibility at a time. Keep old action entry points as thin wrappers and test isolated Python invocation from outside the repository.
2. Move AST filtering, Python annotations, module provenance, native value conversion and display, pytest generation and failure inspection into the adapter. Keep repeat and isolation policy, comparison, budgets, selection and the final save decision in the core.
3. Run Python through the 05 contract. Verify the adapter loads code from the intended revision. Use the basic fixture adapter to check the coordinator without Python-specific flags or pytest imports.
4. Check source packaging, workflow paths, worker digests in evaluation tooling and contributor instructions. Distinguish pinned historical code from live references. Update the component map.

## Acceptance

- [x] The Python adapter passes contract tests. Existing branch review, exact-SHA discovery, saved-report export and Action invocation still work from a checkout.
- [x] Session 04 controls and all five examples retain equivalent results. Any intentional differences are documented and covered.
- [x] The coordinator can drive the basic fixture using adapter metadata. Its comparison logic has no Python AST, module import or pytest knowledge.
- [x] A Python-only run requires no secondary runtime. Public entry points and CI can locate the package without a developer-specific path.

Run common and contract checks. Record final module locations and how to invoke the coordinator for 07. Leave new runtime support to later sessions.

## Handoff

2026-12-14 · Started at `e5d4f74` on main with 23 modified and 11 untracked files from Sessions 01–05. Preserved a separate starting copy. Overlap includes the replay actions, comment reader, contributor and project guides, roadmap and untracked v1 package. Verified the 05 model, client, fixtures, schema, tests and 04 matrix here. Scope is extraction and Python migration only.

**Before extraction.** Ran the five examples and branch reviews from outside the checkout with isolated Python 3.12.13, pytest 8.3.5 and jsonschema 4.25.1. Both stock-feed probes used `293d807ef6584228490e7ac3b26c908bfe5fbad4` → `53146ce775b1ffdb811b1460387d5f12d70ea3d5`.

- `named.py::probe` read the available count from the feed with two units on hand. Both JSON cases compared. The control `available` (0) matched. For `reserved` (integer 2), numeric 0 became false. ID `54793a370051c04b7d36d25176133e2d8400f49d3d974a60f1946e4edbabf492` verified head pass and base fail. Declaring `statistics` instead of `stock_feed` returned 1 with “base: probe module 'statistics' was not loaded from the Git snapshot”, two unavailable cases, zero attempts and null coverage.
- [Generated probe](../../evaluation/replay-examples/stock-feed/probe.py) used type `int` and stored input `"2"`. The count changed from 0 to false and the listing from Sold out to Check availability. Four compared, two left after the limit. ID `e1833d2ad50454c782c2b43046fafa8d1c635322f1b39e209c8f8da4cc8d9056` verified base pass and head fail.

To reproduce the named ID, save these exact lines as `named.py` with a final newline. Use the [stock-feed branch command](../../CONTRIBUTING.md#reference-commands-for-the-python-migration) with this probe and `--expect head`.

```python
from stock_feed import inventory_response
import json
CASES = {"available": 0, "reserved": 2}
def probe(value):
    return json.loads(inventory_response(on_hand=2, reserved=value))["available"]
```

2026-12-14 · **Completed locally.** Review the [component map](../architecture.md#components-and-entry-points), new `src/undertow/{coordinator,git,reports}.py` and `src/undertow/python/`, the five checkout wrappers and replay comment imports, [coordinator](../../tests/test_coordinator.py), [Python](../../tests/test_python_adapter.py) and [evaluation](../../tests/test_replay_sources.py) tests, contract entry point, live evaluation digests and setup documentation. The diff from `e5d4f74` also includes 01–05. Compared all 34 starting paths with the saved working state. The v1 client, domain, schema, contract suite, reliability matrix, replay tests and historical evidence are unchanged.

- The basic fixture first failed on missing package imports. It now confirms a committed 0 → false despite a dirty worktree, using only `execute`. A repeated unavailable case initially counted as unchanged. It now retains its diagnostic and cannot become a finding. The full fixture refuses a save on a mismatched actual observation.
- All 138 prior test outcomes matched. Full discovery ran 155 with two expected historical source-review failures and no skips. Focused replay passed 48, matrix 10, contract 27, coordinator 4 and Python suite 12. The [external checks](../adapters.md#check-compatibility) passed six each for the basic fixture, full fixture and Python project. Public check and export passed on 348 files. `git diff --check` passed.
- The named, unavailable and five generated reviews matched the baseline reports and summaries byte for byte. All six successful reviews retained the verification records and standalone test bytes. All five examples matched saved v1 commit pairs, typed findings and exports. The 21 ordinary tests passed on each side. Only the generated assertion failed opposite the choice, on head for refunds, invoice-export, departure-board and stock-feed and on base for credit-split.
- Isolated commands ran outside the checkout and from the public export, including the local composite Action checks. Stock-feed verified with only Git and `cp` on PATH. No secondary language runtime was used. Hosted dispatch and upload were not exercised. The checkout commands require jsonschema 4.25.1. The pinned export pilot could not load the target exporter without it. Adding the dependency to the job restored a local no-difference calibration without changing the probe or runner pin. Both live evaluators now hash the package and schema. No pilot cases were enrolled.
- [Session 07](07-command-replay.md) is ready. From the repository root use [the runnable coordinator example](../adapters.md#run-a-comparison-through-the-coordinator) with `PYTHONPATH=src`, `Adapter(command)`, `snapshots(repo, base, head)` and `replay(adapter, trees, plans)`. Configuration and command replay remain unimplemented.
