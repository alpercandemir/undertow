# 0001 · Separate the replay engine from language support

Accepted on 2026-12-14.

Keep the coordinator in Python and move runtime knowledge into adapters. Revision resolution, snapshot lifetimes, budgets, repeat checks, comparisons, evidence and the decision to save a verified test apply across languages. Discovery, native values, invocation, code provenance, test generation and assertion diagnostics depend on each runtime.

## Consequences

Preserve the existing Python workflow through its first adapter. A command adapter can exercise projects with an executable entry point before a native integration exists. HTTP support will target local services. A rewrite would cost us the working Git and verification paths without settling any of these boundaries. Revisit distribution if installation proves to be an adoption obstacle.

[Contract design](../plans/05-adapter-contract.md) · [Python migration](../plans/06-python-adapter.md)
