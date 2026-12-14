# Session 08 · JavaScript and TypeScript replay

**Requires 07.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Language order](../adr/0005-native-runtime-order.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md) · [Configuration](07-command-replay.md)

Validate native replay beyond Python. Begin with a small JavaScript library and a TypeScript project built from each snapshot. Reuse the contract fixtures and configuration from 05–07.

## First failing example

Create an async function that preserves a query when options are omitted. Only head clears it for empty options. Replay both inputs and a rejected promise. Require one reproducible difference, correct case identities and a distinct observation for application rejection.

## Work in order

1. Define supported Node.js versions, module formats and TypeScript build path. Pin dependencies and keep the adapter toolchain independent of Python-only runs. Document unsupported layouts and execution commands.
2. Implement the process contract for named cases, synchronous results, promises, thrown errors and rejected promises. Validate code provenance for source and built output. Keep application logging separate from the result channel.
3. Handle values outside the shared format explicitly. Include undefined, non-finite numbers, large integers and cyclic values. Avoid turning those values silently into null.
4. Add a narrow deterministic discovery path for supported changed exports. Generate an editable scenario suggestion, record its limitations and let the user supply missing inputs. Explain why unsupported targets were skipped.
5. Run the same case set against real JS and TS fixtures. Publish minimal examples, capability flags and the adapter contract command.

## Acceptance

- [ ] JS and TS fixtures cover sync, async, rejection, unsupported output and a timeout. Both forms load the intended revision, including a test with stale build output.
- [ ] The suggestion can be edited and executed. A change to an unsupported export cannot be reported as a clean comparison.
- [ ] Application failure is distinguishable from worker failure. Contract, coverage and isolation checks pass without a new language switch in the core.
- [ ] Replay and discovery are advertised accurately. Test generation remains unavailable until 09.

Run common, contract and native fixture checks. Record runtime versions, supported shapes and fixture paths for 09.

## Handoff

Add dated evidence here when work begins.
