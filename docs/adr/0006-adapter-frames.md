# 0006 · Use one pair of files per adapter call

Accepted on 2026-12-14. Completes the transport decision in [0002](0002-adapter-protocol.md).

Give a fresh process absolute paths for one UTF-8 JSON request and one response. Use the prepared snapshot as its working directory when needed. Separate files let a target write arbitrary stdout without corrupting the protocol. They also allow a bounded read after exit. Reject a late, missing, oversized or malformed response and discard output after a process failure. This costs process startup and temporary storage per call.

Use a closed v1 [JSON Schema](../../protocol/v1.schema.json) for both directions. The coordinator uses the same schema as contributors, then checks identities and order across frames. A new request ID binds each operation to one call. Keep the full revision on the batch and require one tagged outcome per named case in order. This avoids repeating common fields while making partial or reordered responses detectable. A matching SHA establishes attribution only. Adapters must check the origin of the code they actually run.

Exchange draft text and an assertion ID. Bind verification to the exact source bytes, evidence ID, assertion and revision. The coordinator checks both proofs and retains the final save decision. Keep protocol versions independent of persisted [report versions](../behavior-replay.md#behavior-report-schema). See the [adapter guide](../adapters.md) for limits, examples and compatibility.
