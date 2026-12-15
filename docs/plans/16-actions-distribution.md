# Session 16 · One caller and versioned distribution

Requires 15. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

A consumer installs one file. Undertow maintains the reusable workflows and release automation. Keep the current configured payment review working during the transition.

## Caller contract

The [one-file example](../examples/undertow-pr.yml) is a rehearsal. Neither workflow has a release tag. Use a full reviewed commit ID for both references during testing.

| In the consumer file | Versioned reference in Undertow | Contract |
| --- | --- | --- |
| `pull_request` on open, reopen and synchronize | `alpercandemir/undertow/.github/workflows/review.yml@<sha>` | Take identity from the event. Reject forks before any execution. Return the comparison and evidence. |
| `workflow_dispatch` on the default branch | `alpercandemir/undertow/.github/workflows/adopt.yml@<sha>` | Forward a required finding reference and a fixed choice of skip, base or head. Default to skip. |

Ship no executable write path in this session. The final caller has one guarded job per event. Scope the caller's grants separately and reduce them further inside each callee according to the [permissions table](../../SECURITY.md#planned-github-actions-permissions). Keep both references on the same revision during upgrades. Use distinct [concurrency groups](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) for automatic comparisons and authorized decisions.

## First failing example

In a disposable consumer repository add only the proposed caller pinned to a reviewed SHA. The [Session 14 example](https://github.com/alpercandemir/undertow-showcase/blob/ef91c6d31c9cee3d843fd83b0bcfc57d8421614d/.github/workflows/undertow-pr.yml) resolves its local reference in the consumer and fails without a second workflow file. Record the failure before changing the caller.

## Work in order

1. Characterize [Session 14](14-actions-review.md) on GitHub first. Check the existing summary, download link and archive layout. Keep the reference outcome in a trusted fixture.
2. Define the small caller at `.github/workflows/undertow.yml`. Declare PR and manual events on the default branch. Call external review and adoption workflows through separate event guards. Keep adoption disabled and without write access until Sessions 20–21. Document the versioned upgrade that enables it.
3. Pin tooling and the engine to reviewed revisions. Resolve engine files from Undertow and scenario files from the consumer. Test dependency pins, caller inputs, event identity, minimum permissions and the previous caller during upgrades. Omit inherited secrets.
4. Add a maintainer workflow that runs CI, builds a candidate, checks compatibility with previous caller inputs and produces generated notes in dry run mode. Require an explicit approval for a separate publish job. Leave release tags and major aliases untouched.

## Acceptance

- [x] The consumer copies one small file, with no local install, vendored engine or project package changes. At this stage the sample still needs its reviewed root scenario.
- [x] Run [installed checks](../../CONTRIBUTING.md#installed-command) and actionlint on caller, callees and release workflow. Exercise a foreign caller checkout, fork, unsupported event, invalid pin and missing permissions.
- [x] Capture the release dry run for a reviewed SHA. An incompatible input or failed test prevents promotion. No public release is created.

## Hosted check

Run a configured payment PR from a second repository using the candidate SHA. Check 6/6 cases, 0 to 5 at 100, exact head and permissions. Upgrade from the prior caller and roll back without duplicate jobs. Record both workflow revisions and the candidate build digest.

## Handoff

2026-12-15 · Started from `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`.
Sessions 14–15 were present locally with unstaged guides, example and installed
checks, plus untracked workflow, decisions, plans and release draft.
In a fresh consumer with just the old example, actionlint
1.7.12 failed to resolve `./.github/workflows/undertow.yml` at line 12.

The local changes cover the caller example, new review, adoption and release
workflows, reusable CI, candidate build, distribution and installed checks,
payment fixture and the user, contributor, security and release guides.
The original Session 14 callee remains unchanged in Undertow. Only the
consumer installs the new caller at that path. No engine, pilot or historical
evidence changed.

### Local checks

The old installed check rejected the new dispatch trigger before migration.
The new checks run the shipped comparison and verification steps in a
foreign repository and reproduce the hosted cases, typed observations,
finding ID and both proofs. The standalone caller passed actionlint 1.7.12
in an otherwise empty repository. Both callees, CI, release and legacy job
also passed. Actionlint accepted the previous
call shape with and without the optional requirements input.

Local evaluation of the guards with `@actions/expressions` 0.3.62 covered
internal PR actions, a fork, push, closed PR and default, other branch and
tag dispatches. The disabled step returned the same message for all choices
and an unknown value. A mismatched checkout SHA stopped the build before
output. The release guard rejected a push, wrong branch, empty
approval, changed SHA and mismatched digest. Only the matching default-branch
dispatch satisfied it. In temporary copies the contract tests rejected
`@main`, mixed SHAs, a missing contents grant and a renamed input.

53 focused tests passed. Full discovery ran 261 with the two historical
expected failures and no skips. All five examples passed 21 existing tests
per side and verified four base choices and one head choice. All 34 installed
checks passed on each of Node 24.24.0 and 26.9.0. Public content and whitespace
checks passed.

### Hosted evidence

[Showcase #10](https://github.com/alpercandemir/undertow-showcase/pull/10)
used dedicated internal test branches. Target and merge base were
`a34db230e16d77b4c196897b0421a8b0a2a3f0c7` throughout. Each row is attempt 1.
The payment tests passed separately on every head.

| Caller at PR head | Resolved reusable workflow revision | Review summary | Evidence / tests artifact IDs |
| --- | --- | --- | --- |
| Session 14 · `ef91c6d31c9cee3d843fd83b0bcfc57d8421614d` | Local · `48caffcee3038e9273b36428a3f9a0324d1b6681` | [49486182323](https://github.com/alpercandemir/undertow-showcase/actions/runs/49486182323#summary-152341357593) | 16852748459 / 16852644861 |
| [One file](https://github.com/alpercandemir/undertow-showcase/blob/1ec183675294d3297f55ffecf6ee54f895f76846/.github/workflows/undertow.yml) · `1ec183675294d3297f55ffecf6ee54f895f76846` | External review and adoption · `748b494c21c4540460c0e841ef8998136b834893` | [49486870743](https://github.com/alpercandemir/undertow-showcase/actions/runs/49486870743#summary-152343645625) | 16854111391 / 16853484616 |
| Rollback · `3a803e1febc35bd19f28cd09bac0a3e77229c276` | Local · `24cd364119e7eda1227c5e5e8b27c48ca9582f1c` | [49487037186](https://github.com/alpercandemir/undertow-showcase/actions/runs/49487037186#summary-152344197479) | 16853638492 / 16854076935 |

Each run executed one comparison with only Contents and Metadata read.
The manual job skipped on the upgraded PR. All three receipts identify the
exact head above. All six cases compared, five matched and the fee at 100
changed from numeric 0 to 5. The [original report](../../tests/data/payment/session14.json)
is the installed test's reference. All three browser summaries
linked to the correct tests archives. Downloaded ZIP digests
matched GitHub. Each review contained summary.md, report.json and review.json.
The test and verification.json under `1/base/` and `1/head/` showed opposite
passes and intended assertion failures. The rollback restored the original tree.
No default branch changed. The dispatch form was checked locally only.

### Release rehearsal

[Dry run 49486859436](https://github.com/alpercandemir/undertow/actions/runs/49486859436#summary-152345193209)
attempt 1 used `748b494c21c4540460c0e841ef8998136b834893` for release and CI.
[Review range](https://github.com/alpercandemir/undertow/compare/2171e6c448bbb5c21e760f45f70e6947f04050be...748b494c21c4540460c0e841ef8998136b834893)
starts at the Session 14 workflow and test snapshot. The source example at
the candidate pins its parent `57de270` with identical callees. The build
repins both references to the candidate. The local guides and handoff are
separate from this test branch.
The engine remains pinned at `69ebbc312a46852b6c3b75e63c8840181cd994dc`.
All five CI jobs passed. General discovery skipped 39 optional Node checks
and recorded the two known expected failures. Each dedicated Node job
passed 42 native tests, six contract checks and 34 installed checks.
The candidate job ran six distribution checks with Contents and Metadata
read only. Publish skipped.

The [candidate ZIP](https://github.com/alpercandemir/undertow/actions/runs/49486859436/artifacts/16852938992)
matched GitHub SHA-256 `bc33c09152d37ae5f2fe2098e49676a100749fd07f5b084fda3d2948053bf097`.
The wheel, source archive, generated notes since v0.5.0 and standalone
caller matched the local build. The SHA-256 of `SHA256SUMS` was
`5a90c252bf34f53b90aea0d0b08d4d8717e846e9b3b8cc6a33ea1ea8e770abed`.
The generated caller, local example and upgraded consumer file were identical.
Artifacts request 14 days of retention.

[Negative control 49487559359](https://github.com/alpercandemir/undertow/actions/runs/49487559359/job/152345915354)
attempt 1 at `51498d2ed8c73840c8f313b70d1bda2d1d9e5827` changed only
`requirements` to a boolean with default false. Actionlint alone accepted
that change locally. The previous caller test failed on the type in CI.
GitHub skipped candidate and publish, with zero artifacts.

The existing CI checkout and setup-node pins produced Node 20 deprecation
warnings on GitHub. The new consumer review did not. No release, tag, alias,
approval or pilot change took place. The preview depends on the candidate
remaining available. Keep the v1.0 hold. Session 16 is complete.
[Session 17](17-project-setup.md) is ready for a separate session.
