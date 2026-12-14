# 0002 · Exchange versioned JSON with adapter processes

Accepted on 2026-12-14.

Use a documented, versioned JSON protocol so an adapter can run in its own runtime and third parties can implement one without changing the coordinator. Undertow already exchanges request and result files with a Python worker. An in-process plugin API would tie every integration to Python.

## Consequences

- Basic support executes explicit cases and reports evidence. Integrated support adds discovery and editable suggestions. Full support also generates and verifies native tests. Advertise individual capabilities so callers can check each operation.
- Keep protocol messages separate from application output and from persisted reports. Independently version the protocol, configuration and reports.
- The coordinator must know which case and revision produced each observation. A process exit code alone cannot prove that an exported assertion caught a change.
- Process separation adds startup and serialization costs. Preserve type distinctions and surface unsupported values. Treat adapters and target programs as trusted executable code.

[Session 05](../plans/05-adapter-contract.md) defines the actual wire format, compatibility tests and error handling. This decision leaves the transport details open.
