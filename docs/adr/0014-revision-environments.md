# 0014 · Bind configured Actions reviews to per-revision dependencies

Accepted on 2026-12-15 for [Session 17](../plans/17-project-setup.md).
Extends [project configuration](0003-project-configuration.md), the
[receipt](0009-installed-review.md) and [Actions lifecycle](0012-actions-lifecycle.md).

[Session 18](0015-automatic-plans.md) applies these checks to every planned module, including automatically selected ones.

## Decision

The reviewed target selects the scenario, probe and any root override.
For that language, inspect the committed tree of each compared revision
before either project install. A changed dependency is part of the comparison.
A PR cannot redirect the legacy target requirements input or activate a new
root policy. Retain the one-file caller and the configuration v1 scenario
identity. A separate optional target file can select one independent project.

Let the adapters interpret their [supported manifests](../pull-requests.md#project-dependencies).
Use public wheels and locked public npm tarballs. Keep source builds,
credentialed registries and project installation hooks outside automatic
preparation. Build disposable package trees away from source and engine
files. Select by full revision for replay and verification. On setup failure
stop before replay and retain only sanitized diagnostics.

A separate `environment.json` records the exact versions, input and installed
tree digests, revision pair, target and timings. Bind its bytes in the
Actions receipt and check the prepared files again at export. Old local
receipts and report IDs retain their existing meaning.

## Consequences

A reproduced change can come from the code, its dependencies or their
interaction. The reviewer decides what matters. A package range or an
unpinned transitive dependency can resolve differently on a later run.
Keep the original record for audit. Hashes detect changes but cannot
authenticate an artifact. Individual directories and import filtering
prevent ordinary cross-contamination. Both revisions still require trust
and share a disposable runner. No cache or prepared directory is published.
