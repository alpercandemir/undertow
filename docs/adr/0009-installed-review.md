# 0009 · Bind a saved review to its effective configuration

[ADR 0013](0013-test-adoption.md) retains this receipt inside Actions and adds trusted run provenance and an explicit decision before any branch write.

[ADR 0015](0015-automatic-plans.md) indexes these receipts across an ordered Actions plan.

Accepted on 2026-12-14. Extends [0003](0003-project-configuration.md) and [0006](0006-adapter-frames.md).

The [installed CLI](../installation.md) separates review from export. Existing Python finding IDs exclude the revision pair. Native reports bind each invocation but cannot detect changes elsewhere in the reviewed case order. Repeating discovery and selecting the first new result could change what the reviewer chose.

Keep each adapter's report and ID algorithm. Write a separate review.json last. Version 1 records the resolved pair, numeric overrides, SHA-256 of the report bytes and a canonical digest of the effective configuration with explicit case order. Keep Python in probe mode for verification. Initialization writes an editable probe for supported declarations and the Python worker binds its bytes and planned inputs. The coordinator still accepts or rejects both proofs.

Export requires the same comparison and settings, an intact report and one linked finding matching the reviewed plan. Reuse existing readers for older evidence. Checksums help detect accidental edits. A person able to replace the report and receipt can recompute them. Trust the source of evidence and review the selected values. Keep package, receipt, protocol, configuration and report versions independent.
