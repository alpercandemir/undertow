# Session 05 · Domain model and adapter contract

**Requires 04.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-009 and UT-010 · [Glossary](../../GLOSSARY.md) · [Core](../adr/0001-language-independent-core.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md)

Define the smallest public boundary that can describe the comparisons from 04 without assuming Python. Inspect the request and result files between `discover.observe` and `run_cases.py`, the persisted report schema and how `review.verify` checks a test.

## First failing example

Send two named cases through a tiny out-of-process fixture adapter. Return a numeric zero for one and a boolean false for the other. Verify that type and case identity survive the round trip. Return a result attributed to the wrong revision and require a diagnostic instead of a comparison.

## Work in order

1. Model revision, scenario, case, observation, comparison, finding, expectation and verification using the glossary. Map the current report to these concepts. Keep live process state and native types outside persisted core values.
2. Specify protocol v1 with machine-checkable message schemas, examples and transport rules. Cover capabilities, execution, optional discovery, generation and verification. Include request correlation, revision provenance, typed outcomes, unavailable reasons, size limits, deadlines and diagnostic channels.
3. Implement the minimum coordinator-side validation and reusable contract tests. Exercise a basic execution-only adapter and a fixture advertising optional operations. Reject unsupported operations explicitly. Keep application stdout separate from protocol frames.
4. Write an adapter author guide with a runnable fixture, compatibility policy and instructions for running the same checks against another adapter. Record material wire-format choices.

## Acceptance

- [x] Valid request and response fixtures validate. Unknown protocol versions, malformed results, missing or duplicate cases, wrong revisions and crashes cannot create findings.
- [x] Unsupported values are explained. Null, zero, false and a missing result stay distinct. Evidence can represent exception types and command exit status independently of harness failures.
- [x] A basic adapter requires no test generator. The protocol and report can evolve independently.
- [x] The new contract tests run in the repository test workflow and the 04 controls still pass.

Run the common checks plus the new contract suite. Record its command for 06–10. Keep the current Python workflow operational during this step.

## Handoff

2026-12-14 · Started UT-009–010 at `e5d4f74` with 20 unstaged paths from Sessions 01–04, including the roadmap, contributor guide and CI, plus untracked `tests/data/behavior-v2.json` and `tests/test_replay_reliability.py`. Verified the CLI and Action matrix, case accounting, isolated confirmation, selection and two-sided verification in this checkout. Scope is the shared model, v1 messages, process contract, fixtures and author guidance. Python migration stays in 06.

2026-12-14 · Completed locally. Review new `src/undertow/`, `protocol/`, [contract tests](../../tests/test_adapter_contract.py), [guide and report mapping](../adapters.md) and [ADR 0006](../adr/0006-adapter-frames.md), plus setup in AGENTS, CONTRIBUTING and CI, the session guide, roadmap and this plan. The diff from `e5d4f74` also contains 01–04. Compared all 22 pre-existing paths with the starting state. Only contributor setup, CI dependency installation and roadmap updates overlap.

- First the fixture lost both case IDs. It now returns `count` as numeric 0 and `enabled` as boolean false. A wrong revision initially passed through. It now raises a diagnostic before any results reach comparison.
- V1 validates the sample pair and rejects unknown versions, mismatched identities, missing or duplicate cases, malformed outcomes, excess bytes, crashes and deadlines. Null, exception type and command status are observations. Unsupported and unavailable outcomes carry reasons. The execution-only fixture requires no generator. Full mode checks both choices against separate snapshots and binds proofs to the draft, assertion and evidence.
- Python 3.12.13, pytest 8.3.5 and jsonschema 4.25.1. For 06–10 run `python3 -B -m unittest discover -s tests -p 'test_adapter_contract.py' -v` (27 passed). The [external command](../adapters.md#check-compatibility) passed six checks in each mode. Focused replay passed 48 and the matrix passed 10. Full discovery ran 138, preserving all 111 baseline outcomes including two expected source-review failures and no skips. Public check passed on 331 files and `git diff --check` passed.
- Across five controls, 21 ordinary tests passed on each side. Only the exported assertion failed opposite the choice. Branch review verified base for refunds, invoice-export, departure-board and stock-feed, head for credit-split. Commit pairs, typed findings and exported bytes matched saved evidence. Action checks were local.
- The fixture uses synthetic identities and a JSON assertion. Real code provenance and native assertion diagnostics remain adapter responsibilities. The Python workflow still uses its original worker and report versions. [Session 06](06-python-adapter.md) is ready to characterize those entry points before migration.
