# 0010 · Preserve observable object key order in input identity

Accepted on 2026-12-14. Clarifies [saved review identity](0009-installed-review.md) after [audit H3](../../evaluation/audit-2026-12-14.md#h3--high--changed-native-arguments-can-reuse-a-verified-review).

JavaScript can enumerate keys in a supplied object. HTTP sends JSON in the supplied order. Sorting keys for hashing alone let two different calls share an identity. Sorting before execution would change the caller's input.

For an invocation, walk the case input depth first in supplied order. Before visiting an object's values, append its list of keys if it has at least two keys. Traverse arrays in order. When the resulting list is nonempty, add it as `input_key_order` to the top-level object **only for hashing**. Apply the existing canonical JSON digest, excluding `evidence_id`. For example, `[{"options":{"b":1,"a":0}}]` contributes `[["b","a"]]`. Returned objects still compare independently of key order.

For HTTP case hashes, walk only the JSON bodies in step order. For installed configuration hashes, concatenate the corresponding input key lists across cases in review order. Neither the extra field nor HTTP payloads are written to the report. Python probe bytes already bind input declarations. Command substitutions already sort object keys. Their existing identities stay unchanged.

The v1 frame and report shapes stay unchanged. Historical evidence remains readable. Hashes stay identical for inputs without multi-key objects. Older native reviews containing such objects cannot establish argument order. Repeat review before draft or verified export, even if the keys originally appeared sorted.
