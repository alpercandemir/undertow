# Session 17 · Detect projects and prepare dependencies

Requires 16. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Prepare the tools needed on each side without requiring a local setup step. Keep package installation separate from scenario selection. [Adapter boundaries](../adr/0001-language-independent-core.md) still apply.

## First failing example

Use a typed Python fee function that imports a pinned dependency. Supply a target requirements file but omit the workflow input. Demonstrate the missing import under the existing job. Include a JS/TS fixture with a lockfile and a clean runner.

## Work in order

1. Inspect committed paths and metadata before executing anything. Detect Python and JS/TS roots deterministically. Distinguish dependency-free code, supported manifests, conflicts and ambiguous workspaces.
2. Support reviewed `requirements.txt`, resolvable project dependencies from `pyproject.toml` and matching `package.json` / `package-lock.json` pairs. Document the precise supported subset. Avoid evaluating arbitrary metadata to detect a project. Keep sources, dependency trees and Undertow itself separate.
3. Prepare each revision in a disposable read-only job environment. Preserve the adapter compiler lock, runtime versions and per-side dependency identities. Reject unreviewed changes to install policy, credentials, unresolved private inputs and unsafe setup. Keep preparation and cache state isolated across revisions.
4. Allow reviewed target settings for special layouts. Diagnose missing tools, multiple roots, changed locks, install failures and unsupported services. Preserve synthetic examples and suppress raw installer output that could expose inputs.

## Acceptance

- [x] Python-only projects need no Node setup. JS/TS fixtures run on supported Node versions with clean TypeScript builds. Run the [adapter checks](../../CONTRIBUTING.md#adapter-contract) and installed distribution tests.
- [x] Exercise dependency-free, manifest, conflicting version, offline failure, source shadowing and changed dependency fixtures. Confirm loaded code comes from the exact snapshot. Preparation failure cannot become an application observation.
- [x] Record per-side environment identity and time. No scenario, app import or installer runs in a writer job.

## Hosted check

Run fresh hosted Python and JS/TS repositories without manual dependency inputs, using configured cases until Session 18. Show a controlled missing dependency and an ambiguous root alongside successful comparisons. Inspect summaries for leakage and evidence of version differences.

## Handoff

2026-12-15 · Started at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d` on main.
Sessions 14–16 were already present as unstaged and untracked files, including
the guides, plans, caller, CI, installed checks, workflows and payment fixture.
The workflows, distribution checks, build script, installed tests and payment
files matched `748b494c21c4540460c0e841ef8998136b834893`. The local caller
already pinned that candidate. Scope is configured review setup and evidence only.

### Review range and first failures

The [integration range](https://github.com/alpercandemir/undertow/compare/748b494c21c4540460c0e841ef8998136b834893...4545e0bbb076ffbfde94177348e0c6cc3f6d56f5)
on `codex/release-candidate/session17` covers preparation, the worker and
receipt changes, review workflow, build notes, distribution and installed
checks, setup tests and locked fixture. The local caller pins the range tip.
The local guides, ADR 0014, roadmap and this handoff are separate. No local
main commit or default-branch update was made.

Before the change the installed job omitted `six==1.17.0` despite a committed
requirements file. The clean interpreter raised `ModuleNotFoundError`.
The typed fee probe attempted 0/6 cases. The clean locked TypeScript fixture
also failed to resolve its module, 0/1. With setup both compared all inputs
and verified both alternatives. A subsequent test changed installed bytes
without changing the result. Export initially succeeded and now refuses.

The first [dry run](https://github.com/alpercandemir/undertow/actions/runs/49490224487)
and [Python](https://github.com/alpercandemir/undertow-showcase/actions/runs/49490365902),
[missing](https://github.com/alpercandemir/undertow-showcase/actions/runs/49490371199),
[ambiguous](https://github.com/alpercandemir/undertow-showcase/actions/runs/49490377395),
[JS](https://github.com/alpercandemir/undertow-showcase/actions/runs/49490381728)
and [TS](https://github.com/alpercandemir/undertow-showcase/actions/runs/49490386648)
controls used `3ab91eb03bd203cc6aa0bc229ad63f20f8b46813` with engine
`1be1651d5d0d538039ff83903cd347530b86d8b0`. The ambiguous check stopped
correctly but described an unknown layout as dependency-free. The final
candidate reports it as unresolved, hashes root paths, rejects optional npm
installs and checks installed identities. Only caller pins changed on the
five consumer heads for the second pass.

### Hosted evidence

[Exact environments, receipts, timings and ZIP digests](17-hosted-evidence.json)
cover the final five Showcase runs. All were attempt 1 on fresh hosted
Ubuntu 24.04 x86-64 runners, image `20261129.29.1`. Each synthetic history
had one caller at `.github/workflows/undertow.yml`, configured target cases
and no dependency input. The event head supplied the caller. GitHub resolved
both external workflows at `4545e0bbb076ffbfde94177348e0c6cc3f6d56f5`.
Review installed engine `90bd93d265d61bb5959c32e2f100e054b17ab5bb`.
Each target was the merge base. Times below are base / head preparation
seconds, including detection and excluding shared tool setup.

| PR and summary | Exact PR head | Seconds | Result |
| --- | --- | --- | --- |
| [#11 Python](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491023089#summary-152357450106) | `eae13339c76b09e34afc2b53fd693f4c7f9a175c` | 0.446 / 0.405 | 6/6 compared, five matched |
| [#12 Missing wheel](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491025163#summary-152357456679) | `ca10ffa87b018b445c7c126ca3cead6856d67bbb` | 0.449 / 0.352 | Expected failure on head, no cases |
| [#13 Multiple roots](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491021842#summary-152357445935) | `664a62d315721f640a10e12e0d5b02779c6a847b` | 0.006 / 0.005 | Expected failure before either install |
| [#14 JS](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491026880#summary-152357463325) | `e2aff8f37952497b46972674478a2aebc5e7bf63` | 0.475 / 0.474 | 3/3 compared, two matched |
| [#15 TS](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491032062#summary-152357480189) | `9e0287b6b3ac91195de33da72147468a52ead682` | 0.372 / 0.388 | 3/3 compared, two matched |

- Python target `eb7ceb166856efcdf103827b8a35767e1760150f` used Python
  3.12.16 and pip 25.0.1. The fee module checked the loaded six version
  (1.16.0 via requirements and 1.17.0 via pyproject) and rejected visible
  engine and jsonschema imports. All three Python runs skipped Node and
  compiler setup. The controls used a nonexistent six 0.0.0 and a second
  requirements directory respectively.
- JS target `faf9b441850d8d1f8080f9ca7404a70aa3109041` and TS target
  `7a8a0875f1ef2036543e8ccefdba198be0d1e859` used Node 24.24.0 and
  npm 11.21.3. Both checked is-number 6.0.0 and 7.0.0 at import. The
  changed lock was visible. A failing postinstall never ran. TypeScript
  5.9.3 emitted fresh code despite a throwing same-name JS file.
- The five job logs granted only Contents and Metadata read. Adoption
  skipped. Browser summaries matched the downloaded evidence and all three
  test links. Eight ZIP hashes matched GitHub. The manifest, lock, report,
  environment and generated test hashes checked out. Each success showed
  one repeated 0 to 5 change at 100. All six test options passed on the
  selected commit and failed at the expected assertion on the other.
  Both negative runs uploaded only setup diagnostics. No synthetic private
  marker, application print, postinstall output or raw project installer
  error appeared in the checked logs, summaries or files.

### Checks and limits

The [final dry run](https://github.com/alpercandemir/undertow/actions/runs/49491012328#summary-152359296751)
used the same candidate for release and CI, attempt 1. All five CI jobs
and candidate passed. Publish skipped. General Linux discovery ran 284
tests with 39 optional skips and two historical expected failures. Node
24.22.3 and 26.13.1 each passed 42 native, six shared contract and 40
installed checks. The five examples and command and HTTP contracts passed.
The candidate job had Contents and Metadata read only and passed six
distribution checks and actionlint. The existing CI pins still warned about
Node 20. Consumer jobs did not.

The [candidate ZIP](https://github.com/alpercandemir/undertow/actions/runs/49491012328/artifacts/16856540152)
matched SHA-256 `dde985a565cd09a56129390647a599150666d8c7f2918379d53965f0c8436461`.
The SHA-256 of `SHA256SUMS` was `7cd1984642701f068fc6f5a6e15839ea835befddabb1f6c9bcd00004a23afc4c`.
All four files matched the manifest. The generated caller matched the local
example and all five heads byte for byte.

Local macOS checks used Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1
and PyYAML 6.0.3. All 53 focused tests, 23 setup checks, six distribution
checks, 29 adapter contract tests, 13 Python adapter and six coordinator
checks passed. Python, command and HTTP passed six shared checks each.
All three command fixtures passed. Both Node 24.24.0 and 26.9.0 passed
six shared checks, 42 native tests with clean locked TypeScript 5.9.3 and
40 installed checks each. All five examples passed 21 existing tests on
each side and verified four base choices and one head choice. Actionlint
1.7.12 passed on the standalone caller, both callees, legacy job, CI and
release workflow.

An intermediate full run overlapped the root redaction change and failed
one stale test looking for the old field. The final local suite ran 284
tests with no skips and only the two pre-existing expected failures,
`test_configuration_table_threshold` and `test_threshold_assigned_inside_helper`.
Public content, whitespace and source distribution link checks passed.

Local controls also covered a simulated offline npm failure with private
stderr, missing Node, unsafe requirements and registries, symlinks,
version conflicts, root selection, source shadowing, legacy target pins
with a transitive wheel and dependency-only changes. These expand the
hosted sample without establishing general package compatibility.
The [supported subset](../pull-requests.md#project-dependencies) excludes
private dependencies, arbitrary builds and services. Ranges can drift
between runs. Verification retains the pytest harness. Both sides share
a trusted runner. Archives request 14 days of retention.

No automatic case discovery, comment, test selection or commit was added.
The five draft PRs remain unmerged on dedicated branches. Both default
branches stayed unchanged. No release or public tag was created.

Session 17 is complete. [Session 18](18-automatic-discovery.md) is ready for a separate session. Keep the preview SHAs available and retain the v1.0 hold.
