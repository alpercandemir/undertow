# Session 07 · Configuration and universal command replay

> **Transition note · 2026-12-15** — The root configuration remains the explicit scenario format. [Session 18](18-automatic-discovery.md) adds automatic discovery alongside it.

**Requires 06.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Configuration](../adr/0003-project-configuration.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Python extraction](06-python-adapter.md) · [Security guidance](../../SECURITY.md)

Let a maintainer replay an existing executable without writing a language-specific probe. Follow the coordinator locations and contract test invocation recorded in 05–06. Expose a documented checkout command now so the workflow works before packaging in 11.

## First failing example

Use a local shipping command and inputs 49, 50 and 51. Change a free-shipping threshold from inclusive to exclusive. Expect one finding at 50, with two unchanged controls. Add a variant where stdout is identical but the exit code changes.

## Work in order

1. Define version 1 of `undertow.yml` and publish JSON Schema plus editor instructions. Specify names, typed cases, argument arrays, preparation steps, timeouts, repeat limits, comparison fields, paths and precedence with explicit CLI flags. Fail invalid or ambiguous configurations before executing anything.
2. Read one trusted scenario definition for both revisions. Run per-revision preparation in separate workspaces. Use argument arrays with literal substitution, an explicit environment and bounded output. Explain executable resolution, cleanup and build provenance.
3. Implement a basic command adapter. Compare configured stdout, stderr, exit code and structured JSON. Document exact comparison defaults and explicitly ignored fields. Distinguish a program's nonzero exit from a missing command, build failure, truncation or timeout.
4. Provide three runnable fixtures in distinct ecosystems, such as Python, Node.js and Go. Include a compiled example with a revision-specific build. Document prerequisites and CI coverage without adding mandatory toolchains to Python-only runs.

## Acceptance

- [x] Schema and runtime agree on valid and invalid fixtures. An argument containing spaces arrives intact. Invalid settings launch no process.
- [x] All three ecosystems show an expected difference and unchanged control. Build products cannot leak between revisions. No change to core comparison rules is needed per language.
- [x] Structured output distinguishes false from zero. Ignoring one field preserves unrelated differences. Preparation failure, excessive output and timeout each produce useful diagnostics and clean up children.
- [x] Command-only users can inspect evidence. Unsupported native export is explained without a verified artifact.

Run common, contract and fixture checks. Record actual tool versions and commands. Keep service orchestration for 10.

## Handoff

2026-12-14 · Started at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 32 modified and 29 untracked files from 01–06. Verified the extracted Git helpers, coordinator, adapter client, Python worker, contract suite and reliability matrix. Saved the starting files for comparison, including overlapping coordinator, roadmap, guide and CI edits. Scope covers configuration, basic command replay, checkout evidence and three fixtures.

2026-12-14 · **Completed locally.** Review the [checkout script](../../actions/behavior-replay/command.py), [command package](../../src/undertow/command/), [schema](../../schema/undertow-v1.schema.json), [fixtures](../../examples/command-replay/), `tests/{command_contract,test_command_*}.py` and [guide](../command-replay.md). The diff from `e5d4f74` includes 01–06. Of the 61 starting paths, 52 stayed byte-identical. Reviewed additions to the untracked coordinator and adapter guide and the existing CI, AGENTS, contributor guide, README, architecture, roadmap and session instructions. The coordinator now accepts 2–5 runs per side with the same two-run default. No language-specific branches, protocol changes, pilot edits or historical result changes.

- Both shipping tests first failed with checkout exit 2 because the command did not exist. In Python, Node.js and C the [documented run](../command-replay.md#try-the-example) compared all three inputs. Only 50 changed from free to paid. The exit-only case kept identical stdout with status 0 → 3. The C invocation rebuilt with `cc -std=c11 shipping.c -o shipping`. A missing head product stayed unavailable despite a successful base build and a dirty checkout copy.
- Invalid timeout initially reached Git. Validation now stops before launch. The schema and reader agreed on the configuration fixtures. Literal spaces, typed JSON, clean case files, a third unstable repeat and explicit environment settings passed. Ignoring a timestamp kept both a nested change and numeric 0 → false. Timeout and overflow initially compared as exits and children survived failed preparation. All three now give diagnostics and prevent delayed child writes. The saved finding hash reproduces from the report without publishing command lines or environment settings. The summary explains unsupported export. Only the report pair is saved.
- macOS arm64, Git 2.54.0, Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, Node.js v26.9.0 and Apple Clang 21.0.0. Ran the [common commands](../../AGENTS.md#checks-from-the-repository-root), [contract invocations](../adapters.md#check-compatibility), [matrix](../../CONTRIBUTING.md#replay-reliability-matrix) and [fixture checks](../../CONTRIBUTING.md#command-replay). Full discovery ran 176 with all 155 prior outcomes unchanged, two expected historical source-review failures and zero skips. Focused replay 48, matrix 10, protocol 27, coordinator 4, Python adapter 12 and command tests 21 including three fixtures passed. All four external contract runs passed six each. Public content passed on 368 files and `git diff --check` passed.
- All five fresh examples matched saved commit pairs, typed findings, test source bytes and verification outcomes. All 21 ordinary tests passed on each side. Only the exported test failed opposite the choice, on base for credit-split and head for the other four. Stock-feed verified base pass and head fail without PyYAML and with only Git and `cp` on PATH.
- Ran the new CI job's shell commands locally. Hosted Linux CI remains untested. Use trusted projects and tools. Detached processes, external caches and dependencies outside the snapshots remain outside isolation. [Session 08](08-javascript-replay.md) is next. Session 10 also meets its prerequisite. Neither was started.
