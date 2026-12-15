# 0012 · Use one GitHub Actions workflow for the entire review

Accepted on 2026-12-15 for Sessions 15–23. Implementation starts in
[Session 16](../plans/16-actions-distribution.md). Extends [0003](0003-project-configuration.md)
and replaces the onboarding and single-job assumptions of [0011](0011-actions-review.md).
[0013](0013-test-adoption.md) governs the optional test commit.

[ADR 0016](0016-pr-feedback.md) implements advisory publication, ownership and the caller permission upgrade.

## Why

A reviewer should be able to see a payment change from 0 to 5, decide whether
it matters and protect either outcome without installing tools, handling archives
or knowing Git commands. A standalone comparison already works. Packaging it as
a second local workflow leaves the last step outside the review.

## Decision

A team adds one small caller at `.github/workflows/undertow.yml`. It declares
`pull_request` and `workflow_dispatch`, with separate conditional calls to
versioned review and adoption workflows. The customer owns triggers and grants
permissions. Undertow owns installation, orchestration, comparison, verification
and updates. Keep the CLI internal for runners, development and reproduction.
Require no separate service, GitHub App, model, provider key or personal token.

| Event | What happens | How it ends |
| --- | --- | --- |
| Internal PR opened, reopened or updated | Replace outdated work for this PR. Resolve the target tip, merge base and exact candidate. Prepare isolated tools. | A check and a run summary account for every case. |
| Current report available | A separate publisher validates evidence and reconciles a single PR comment. | A reviewer can stop here without generating a test. |
| Authorized user chooses a finding | Validate the saved comparison, verify only the chosen expectation and guard the write. | One test commit on the PR branch or a specific reason for no change. |

Support trusted internal branches only. Skip forks before checkout. Separate
execution from comment and repository writes. Keep checks advisory. Repository
administrators control branch requirements. Never ask a team to bypass them.
See [GitHub permission inheritance](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
and [our security model](../../SECURITY.md).

## Automatic coverage

Detect supported Python, JavaScript and TypeScript changes without importing
project code during discovery. Use deterministic, bounded inputs derived from
declarations and thresholds. Resolve dependencies from reviewed manifests.
Keep build tools and installed packages separate from the source under test.

A root `undertow.yml` supplements discovery. Read it and probes from the event's
target tip. Validate before execution. Missing configuration is normal. Invalid
configuration needs an explicit diagnostic. Run the same ordered plan on both
revisions. Combine identical cases only when the invocation, scenario, types,
observable input order and comparison rules agree. Retain both sources.
Explicit command and HTTP scenarios provide evidence only.

Discovery has [historically missed all 21 comparisons](../../evaluation/benchmark.md#what-the-probes-added)
in one trial. Report absent targets, partial coverage and unavailable cases
separately. A clean check cannot establish equivalence for untested inputs.

## Delivery and costs

Use a reviewed immutable revision during validation. Publish GitHub Releases
with semantic versions, generated notes, hosted compatibility checks and
maintainer approval. A moving major tag such as `v1` belongs to a stable release.
The [release plan](../plans/23-release-validation.md) keeps preview, stable and
Marketplace decisions separate.

Two events and separate permission scopes add a few lines to the caller. They
let the automatic review stay independent of authorizing a commit. Cancel
obsolete comparisons and bound work. [Session 22](../plans/22-actions-reliability.md)
measures the two, five and fifteen minute targets. Retain old evidence and
migrate integrations according to [Session 15](../plans/15-actions-transition.md).
