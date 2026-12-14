# Session 11 · Installable CLI and first review

**Requires 09 and 10.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Configuration](../adr/0003-project-configuration.md) · [Monorepo](../adr/0004-monorepo.md) · [Native export](09-native-export.md) · [HTTP](10-http-replay.md)

Make the first successful comparison possible from a project's own directory. Use the actual adapter commands and prerequisites from 06–10. Prioritize a path that needs no handwritten probe for a supported example.

## First failing example

Install a local build in a clean environment outside the source checkout. From a disposable two-commit example, run the installed command to initialize, diagnose, review and export where supported. Record the first manual intervention or failure. Repeat with the source checkout absent from import paths.

## Work in order

1. Package a console entry point and required schemas, worker files and adapter metadata. Test installation from a built distribution. Keep optional runtime requirements explicit. Preserve documented action and script paths.
2. Implement `undertow init` with editable deterministic suggestions, an explicit fallback for ambiguous projects and protection against overwriting user files. Implement `undertow doctor` for Git refs, runtimes, toolchains and configuration diagnostics.
3. Connect `undertow review` to the reviewed configuration, merge base, evidence location, partial coverage and case selection. Connect `undertow export` to saved evidence, identity checks and two-sided verification. Support noninteractive use with predictable exit codes.
4. Update the README, contributor checks, local guide and examples. Show one quick path first, then a capability table and troubleshooting. Defer standalone discover, replay, report and adapters commands unless needed for the core workflow.

## Acceptance

- [ ] A fresh local installation works outside the source tree. Repeating initialization preserves user edits. Missing prerequisites produce an actionable diagnostic.
- [ ] A maintainer can complete a supported scenario without authoring a probe, select a finding and verify a native test. A command-only review explains its available operations.
- [ ] Python, JS/TS, command and HTTP examples are discoverable. No optional runtime is needed just to show help or use the Python path.
- [ ] Record elapsed time, setup steps, prerequisites and any manual intervention. Compare with the five-minute target and document gaps for 12.

Run common checks, packaging smoke tests and the four example paths. Build locally. Publishing a package is outside this session.

## Handoff

Add dated evidence here when work begins.
