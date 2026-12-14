# 0003 · Use undertow.yml and JSON Schema

Accepted on 2026-12-14.

Use a versioned repository-level `undertow.yml` with a matching JSON Schema for validation and editor support. A language-neutral configuration gives maintainers one place for cases, preparation steps and comparison settings across runtimes. Python package metadata would make this awkward for other ecosystems.

## Consequences

Validate a reviewed configuration before starting programs. Use the same scenario definition for base and head. Treat executable settings as trusted input and keep secrets outside saved evidence. Retain existing explicit Python probe commands during migration. [Session 07](../plans/07-command-replay.md) defines the fields and precedence and tests schema and runtime agreement.
