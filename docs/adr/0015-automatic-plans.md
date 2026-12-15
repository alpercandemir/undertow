# 0015 · Keep one ordered Actions plan and a receipt per scenario

[Session 21](0019-selected-test-commit.md) implements one conditional
test commit after a fresh choice. This record retains its original scope.

Accepted on 2026-12-15 for [Session 18](../plans/18-automatic-discovery.md).
Extends [configuration](0003-project-configuration.md), [saved review](0009-installed-review.md),
[ordered inputs](0010-ordered-input-identity.md) and [revision environments](0014-revision-environments.md).

## Decision

The installed contributor command still reviews one explicit scenario. The
Actions entry point owns a collection of scenarios. Read the optional scenario
and probe at the target tip, checking their bytes against regular Git blobs.
Plan before installing packages. A missing scenario permits discovery. A bad
scenario stops the review. Ignore proposed configuration on the head.

Keep the configured group first, including its original case IDs, ordering,
repeat count and finding limit. Follow with changed declarations in lexical
path and name order. Generate inputs in the adapters. Keep Python forwarding
code in runner scratch space, outside both snapshots and the evidence archive.
This reuses the probe-bound exporter and leaves the consumer tree untouched.
Use separate preparation directories for different adapters and each revision.

Only consume an automatic case into a reviewed group for a matching direct
call with the same observation rules. For native functions require the
same module, export, default invocation timeout and ordered argument bytes.
For Python require a single imported function, a literal named table and
a plain one-argument forwarding function with no other statements. A probe
that converts a result, adds setup or observes other modules stays separate.
Keep the configured case's settings and attach the automatic target and case
ID to both source labels. Preserve distinct reviewed case names. The original
finding limit can leave later cases unevaluated, even with shared provenance.

## Evidence

Write an independent version 1 `plan.json` envelope. Hash its `plan` value
as compact JSON using Python's ASCII escapes, insertion order, no nonfinite
numbers and no whitespace. This preserves every nested key order. It binds
the target, comparison pair, parser versions, limits, exclusions, reviewed
configuration digest, effective settings, ordered cases and origins. The
envelope adds coverage, timing, full finding IDs, report locations and an
ordered list of receipt digests. Timings stay outside the deterministic hash.
Each receipt covers the actual report and environment bytes. HTTP request
bodies, command definitions and environment values stay behind digests.
Regeneration requires the same engine, target and compared commits.

Keep the first report and receipt at the archive root for existing readers.
Additional groups use numbered directories. A run with no group has no
report or receipt. Before eager verification reconstruct the plan, check
its identity and receipt links and use the existing proof gates. These
hashes detect drift. They cannot authenticate a substituted archive or
authorize a repository write. [Adoption](0013-test-adoption.md) remains pending.
