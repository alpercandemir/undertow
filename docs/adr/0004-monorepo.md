# 0004 · Keep official integrations in one repository

Accepted on 2026-12-14.

Keep the coordinator, official adapters, shared protocol fixtures, examples, evaluations and documentation together. During protocol development a single change can demonstrate that producers, consumers and examples still agree. Separate repositories would require coordinating multiple releases for the same change.

## Consequences

Keep runtime dependencies local to their adapters so a Python-only review can run without Node.js. Use small, independently reviewable changes and run the same contract tests against each official integration. External adapters remain possible through [the protocol](0002-adapter-protocol.md).
