# 0017 · Validate a real fork PR after release

Accepted on 2026-12-15. Changes the timing of one hosted check in
[Session 19](../plans/19-pr-feedback.md). The [preflight](../plans/19-fork-preflight.json)
found no Showcase fork or cross-repository run.

## Decision

Move the real cross-repository `pull_request` exercise to the
[post-release checklist](../release-notes.md#post-release-fork-validation).
Run it after merge, push and publication against the released caller and pins.
It remains unverified and does not block Sessions 19–23 or publication.
Keep all other acceptance checks, release approvals and the v1.0 hold in force.

## Consequences

GitHub's handling of the released caller on a fork PR will be unknown at
publication. Disclose that gap in the release assessment and notes. Continue
to require the same-repository guards, local fork rejection tests and
read-only execution. Any observed failure still requires investigation.
The eventual result applies only to the revisions exercised. Preserve the
original Session 19 ledger.
