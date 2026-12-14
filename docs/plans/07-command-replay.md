# Session 07 · Configuration and universal command replay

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

- [ ] Schema and runtime agree on valid and invalid fixtures. An argument containing spaces arrives intact. Invalid settings launch no process.
- [ ] All three ecosystems show an expected difference and unchanged control. Build products cannot leak between revisions. No change to core comparison rules is needed per language.
- [ ] Structured output distinguishes false from zero. Ignoring one field preserves unrelated differences. Preparation failure, excessive output and timeout each produce useful diagnostics and clean up children.
- [ ] Command-only users can inspect evidence. Unsupported native export is explained without a verified artifact.

Run common, contract and fixture checks. Record actual tool versions and commands. Keep service orchestration for 10.

## Handoff

Add dated evidence here when work begins.
