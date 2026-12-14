# Session 10 · Local HTTP scenarios

**Requires 07.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Core](../adr/0001-language-independent-core.md) · [Configuration](../adr/0003-project-configuration.md) · [Command execution](07-command-replay.md) · [Security guidance](../../SECURITY.md)

Compare two local services through their observable HTTP behavior. This session depends on 07 and can proceed independently of 08–09. Reuse process preparation, deadlines, structured comparisons and cleanup.

## First failing example

Launch a small local order service per revision with separate fixture storage. Send the same order to both. Preserve status 201, change a discount from zero to null and vary a request ID. Ignoring only the request ID must leave the discount finding visible. Confirm the case again with clean state.

## Work in order

1. Extend configuration and schema for startup, readiness, local endpoint, method, request fixture, named response fields, comparison rules and time limits. Document defaults and review what can appear in evidence.
2. Start each service from its own prepared snapshot. Allocate separate loopback ports and disposable state. Check readiness with a deadline. Clean up processes and storage after success, failure or interruption.
3. Compare status, configured headers, text or structured bodies. Handle header case, malformed responses and timeouts deliberately. Apply narrow ignore rules before repeat checks. Report which rules applied.
4. Exercise a short ordered sequence such as create then read. Reset fixtures between repeats and confirm the whole sequence as one case. Reject unintended external destinations and redirects. Document any limits on controlling the child service's own network access.
5. Ship a runnable local example and troubleshooting guide. Defer production targets, shared databases and general infrastructure provisioning.

## Acceptance

- [ ] The order example detects zero versus null and ignores the selected ID only. A response differing solely by the ID compares unchanged. Status-only and header-only changes are covered.
- [ ] A delayed startup, port failure and invalid response have distinct diagnostics. No leftover child process, listener or fixture data affects another run.
- [ ] The ordered sequence repeats independently. The fixtures need no external service or secrets. Restricted destinations cannot be reached by the replay client through a redirect.
- [ ] Schema, capability report and example agree on the supported operations.

Run common, contract and local service checks. Record startup, cleanup and reproducibility evidence for 11.

## Handoff

Add dated evidence here when work begins.
