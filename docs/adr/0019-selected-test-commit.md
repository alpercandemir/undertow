# 0019 · Verify one test and condition its commit on the reviewed head

2026-12-15 · Session 21 implementation of [0013](0013-test-adoption.md).
Retains [0018](0018-decision-preview.md) evidence checks. Supersedes its
preview-only boundary for the new caller. See the [session record](../plans/21-test-commit.md)
for the status of hosted acceptance.

## Authority

Automatic review saves the comparison and reconciles feedback without
export. Skip produces no selection. Require attempt one of both the dispatch
and its source review. Resolve the writer and the open internal PR twice
during selection. Match the default branch tip, target ref, exact head,
workflow references and trusted templates. Check the caller Git blob against
the engine's template with both pins replaced, allowing the [single literal
requirements override](../pull-requests.md#upgrade-or-roll-back). Even matching
copies of a different form on both branches cannot authorize a write.

Bind one dispatch ID, actor and actor ID, PR, branches, three comparison
revisions, default tip, engine, workflow pin, full reference, side, plan
and receipt. Only a new choice can use a new review. The earlier preview
and any prior test commit convey no authority.

## Placement

The verifier rebuilds the ordered plan and checks every configuration and
environment. Only setup durations can differ. Recheck the installed tree
digest and receipt before generation. The two proofs required by [0006](0006-adapter-frames.md)
are repeated on new snapshots at the proposed path. Both pairs must agree
with the same bytes, assertion identity, exact revisions and typed finding.

- A recognized direct Python probe contributes the import and selected
  argument. Leave its other cases and comments out of the test. A transformed
  result, arbitrary setup or a different calling convention stays report-only.
  Normal pytest collection from the root must find the generated function
  under the project settings. Only that function runs in the placement check.
- A Node test uses repository-root module resolution. Check default
  discovery with the adapter reporter and refuse other failures. TypeScript
  requires a clean root build emitting ES2022 modules to `dist/` as well as
  the independent adapter build. The committed file uses the same import
  in both checks.
- Require one matching root `test/` or `tests/` convention on both sides.
  Derive the name from the module, function and a finding ID prefix. Require
  the full ID for every evidence check. Reject existing paths, reserved
  adapter filenames, linked test paths and ambiguous or unsupported runners.
  Refuse hidden input or return literals and sensitive markers. Use only
  reviewed synthetic data. No filter can identify every private value.

## Delivery

Only `test.txt` and `proof.json` cross the verification boundary. The new
job checks its own successful upload and marker, download integrity, exact
decision, source review and both proof pairs. It derives the expected bytes
from trusted templates and validated data. It inspects Git trees and bounded
blobs without a project checkout, interpreter for project code or packages.
A truncated tree, more than 40 blob reads per tree or an uncertain layout
stops delivery.

Serialize writers by repository and PR. Revalidate the decision and read
the unprotected branch immediately before submitting a single [conditional
addition](https://docs.github.com/en/graphql/reference/commits#createcommitonbranchinput).
Only the head comparison is atomic. Access, PR state and target reads can
race the mutation. Reconcile the observed tip against the message, single
parent and full set of leaf paths, modes, sizes and object IDs. An uncertain
response never triggers another mutation. A moved tip or conflicting result
requires inspection even if the server accepted the write.

The summary links the commit and separate proof and samples other Actions
runs on that commit. Check the PR for later results, external CI or [approval
requirements](https://docs.github.com/en/actions/concepts/security/github_token#when-github_token-triggers-workflow-runs).
An absent run gives no evidence that the suite passed.

In [hosted acceptance](../plans/21-test-commit.md#hosted-acceptance), GitHub
created two approval-required PR runs per test commit after the writer's
snapshot. The project suite ran independently on the verified commit.
Approving a PR workflow or running the suite grants no adoption decision.
