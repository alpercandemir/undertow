# Session 18 · Compare automatically discovered and configured cases

Requires 17. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Make absence of a root scenario normal. Keep the [schema](../adr/0003-project-configuration.md) for optional additions and [ordered identity](../adr/0010-ordered-input-identity.md) for all inputs. Keep the unchanged trial as a baseline.

## First failing example

Open a PR that changes `amount >= 100` to `amount > 100` in a typed fee function with no root configuration. The current job reports incomplete setup. Require comparable controls at 99 and 101 and a confirmed difference at 100.

## Work in order

1. Characterize the existing Python direct replay, installed suggestions and JS/TS discovery on changed public declarations. Inspect both revisions without importing project code. Generate deterministic cases for supported signatures and boundary values. Record exclusions and enforce the work budget.
2. Plan eligible targets in stable order. Validate explicit configuration and probe bytes from the target tip. Merge those cases with discovered cases, including when unrelated configured command or HTTP cases exist. Keep runtime rules inside adapters.
3. Deduplicate only equivalent invocations and observation rules. Preserve provenance and ordered inputs. Test omitted vs empty, zero vs false, argument key order and identical display names. Reuse one effective plan on both commits, including clean snapshots, repeats and isolated confirmation.
4. Save the complete plan identity and settings needed for later selection. Version any new envelope separately from existing reports. Publish only suitable evidence. Preserve older readers. Measure discovery separately from configured hits on a fresh corpus and rerun the historical comparison into separate storage where available.

## Acceptance

- [x] Exercise Python, JS and TS with no configuration, explicit only, mixed, overlapping, invalid and ambiguous cases. Use the [reliability matrix](../../CONTRIBUTING.md#replay-reliability-matrix) plus installed checks.
- [x] No import at discovery, model request, API key, credential or generated project file is required. Unchanged ordering and inputs reproduce the plan. Both sources remain visible after deduplication.
- [x] Report counts for changed, eligible and skipped targets and planned, attempted and comparable cases. Zero eligible targets differs from failed setup and unchanged behavior. Keep command and HTTP report-only.

## Hosted check

Run the threshold PR and a native options PR with just the caller. Add a reviewed overlapping scenario plus a new control. Inspect both plans, coverage and target order. Save one negative example with no supported change and one with an invalid declaration. Report denominators and missed targets.

## Handoff

2026-12-15 · Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d`.
33 modified and 32 untracked files already covered Sessions 14–17, guides,
plans and decisions. After fetching the Session 17 branch, every implementation,
workflow, script and test blob matched `4545e0bbb076ffbfde94177348e0c6cc3f6d56f5`.
The local example already pinned that candidate. Scope is read-only Actions
discovery, comparison, measurement and continued proof compatibility.

[Showcase #16](https://github.com/alpercandemir/undertow-showcase/pull/16)
at `bd71667fc4b344efdfe33621d3afa1d93c76f4cc` against
`deb3b997b2831c4a7065b9835e1a3f66f0b1fcbb` changed only the typed fee
threshold. [Attempt 1](https://github.com/alpercandemir/undertow-showcase/actions/runs/49492209384)
failed with “Review incomplete” before comparison. The caller pinned Session 17.
Three direct discovery checks, two native discovery checks and four installed
checks characterized the original behavior before implementation.

### Implementation and review

The [integration range](https://github.com/alpercandemir/undertow/compare/4545e0bbb076ffbfde94177348e0c6cc3f6d56f5...0109de46a86137415b62e154b5ae889905e5ac21)
on `codex/release-candidate/session18` contains the planner, Actions runner,
Python and native adapters, shared setup, HTTP projection, proof integration,
tests, review workflow, CI and candidate instructions. The candidate pins
engine `848e2d065af488a80dbdea27dd2d64f111a0c150`. The caller in this
checkout and the distributed caller pin both reusable workflows to
`0109de46a86137415b62e154b5ae889905e5ac21`. The candidate's source example
pins its previous workflow revision until the build replaces both references.
The local guides, [plan decision](../adr/0015-automatic-plans.md), handoff,
measurement runner and caller update are separate from the branch. Local
main and its index stayed at the original revision.

The first [rehearsal](https://github.com/alpercandemir/undertow/actions/runs/49493824497)
used `65ae34371e026816ac5d7368f08f43693a96c090` and engine
`606973e7aff1935df298aefb06e8847780316992`. After the hosted checks, a
local multi-module control showed that a valid first module could mask a
later setup error. The final engine requires all paths to pass before
installing. It also records parser versions and exclusion reasons and
rejects duplicate probe functions and unsupported callback types. Only
the caller pins changed on each of the eight PRs for the second rehearsal.

### Hosted evidence

[Exact target tips, merge bases, caller heads, run times, environments, plans and artifact identities](18-hosted-evidence.json)
cover the final Showcase runs. All used attempt 1, Ubuntu 24.04 x86-64
image `20261129.29.1`, one read-only job with Contents and Metadata read,
and a skipped adoption job. Each target was its PR's merge base. No manual
dependency input was supplied. Times are seconds for base / head preparation,
discovery and comparison. They exclude shared tool installation and verification.

| PR and summary | Setup | Discovery | Comparison | Result |
| --- | --- | --- | --- | --- |
| [#16 Python fee](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494590612#summary-152369310890) | .003 / .003 | .0817 | .9418 | 3/3, controls 99 and 101 matched, 0 to 5 at 100 |
| [#17 JS options](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494593547#summary-152369322404) | .007 / .007 | .2298 | 1.4350 | 3/3, only the empty object changed from default to an empty string |
| [#18 TS dependencies](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494599913#summary-152369343542) | .598 / .571 | .2949 | 6.0115 | 5/5, active before volume, true to false at 33 |
| [#19 Reviewed overlap](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494602829#summary-152369352903) | .011 / .010 | .2149 | 2.1252 | 4/4, one shared empty object, one new control, two remaining automatic inputs |
| [#20 Python packages](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494609010#summary-152369374695) | .367 / .359 | .0047 | .9494 | 3/3, true to false at 14 |
| [#21 Two arguments](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494610125#summary-152369377887) | .004 / .003 | .0737 | 0 | One unsupported signature, no eligible targets |
| [#22 Malformed TS](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494616410#summary-152369398400) | .004 / .003 | .2067 | 0 | Invalid declaration, one excluded file, target count unknown within it |
| [#23 Invalid target configuration](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494618322#summary-152369403820) | — | — | — | Expected failure before replay, no artifacts |

The fee and options projects contained only source and the caller. Python
3.12.16 jobs skipped Node. The package fixture checked six 1.16.0 on base,
1.17.0 on head and absence of Undertow and jsonschema from application
imports. Native jobs used Node 24.24.0 and the locked TS 5.9.3 parser.
The TS comparison installed is-number 7.0.0 on both sides and ignored a
throwing adjacent JS file during clean builds. The mixed run retained both
sources on `empty`, the configured `custom` control, omission and an explicit
empty field. Seven completed plans yielded 18/18 comparable cases and five
findings after two batches per revision and isolated confirmation. Neither
empty plan reported unchanged behavior. The invalid configuration ran no cases.

Inspected the eight browser summaries, job permissions, logs and all 12
downloaded ZIPs. The five test links, archive digests, ordered plan hashes,
receipts, report hashes, runtime records, manifest and lock hashes matched.
Ten verified options each passed on the chosen side and failed with the
recorded observation on the other. No synthetic marker or raw installer
error appeared in the inspected evidence, summaries or logs. Access to
the same trusted runner still permits side effects. Evidence retention
requests 14 days. Checksums alone cannot authenticate an archive.

### Discovery measurements

The [fresh runner](../../evaluation/automatic_discovery.py) created 18 distinct
commit pairs, six per language, with 15 behavior changes and three equivalent
controls. Each pair first ran with no configuration. A separate target commit
then supplied a single hand-picked witness without changing the compared
pair. Each language had five known changes. Hits count pairs with at least
one finding. Several cases can reveal the same change.

| Language | Eligible targets / pairs | Comparable automatic cases | Automatic findings | Automatic hits / changes | Configured witness hits / changes | Combined comparable cases |
| --- | --- | --- | --- | --- | --- | --- |
| Python | 5/6 | 16/16 | 4 | 3/5 | 5/5 | 18/18 |
| JavaScript | 5/6 | 11/11 | 4 | 4/5 | 5/5 | 14/14 |
| TypeScript | 5/6 | 11/11 | 6 | 4/5 | 5/5 | 12/12 |
| Total | 15/18 | 38/38 | 14 | 11/15 | 15/15 | 44/44 |

All three controls matched. Discovery skipped Python `area` and TS `delta`
(two arguments) and JS `ready` (an arrow export). Python `retry` qualified
but the default inputs missed the named constant 17. Combined plans yielded
19 findings, including shared cases. The witness count overlaps automatic
hits. These are synthetic examples selected with knowledge of the edits.
Automatic preparation totaled 1.000 / .987 seconds, discovery 4.850 and
comparison 41.540. With additions the totals were 1.176 / 1.160, 4.909 and
64.346 seconds. These are sums over local tasks with two workers.

A [historical rerun](../../evaluation/benchmark.md#reproduce) used new storage
and the original 20 pairs plus Click stdin. All 35 distinct test suites passed.
The original direct path still yielded 0/21 eligible comparisons. The new
static planner also selected 0/21. Across 82 changed declaration records it
excluded 35 missing counterparts, 28 unsupported signatures, 18 module or
name exclusions and one ambiguous declaration. The 41 historical probe
runs compared 707 inputs and found differences on five pairs. The historical
labels, results, enrollment and pilot inputs remain untouched. The fresh
corpus cannot establish general coverage or reviewer value.

### Checks and limits

The [final dry run](https://github.com/alpercandemir/undertow/actions/runs/49494545259#summary-152371013750)
used the final candidate for both release and CI, attempt 1. All five Linux
CI jobs and the candidate job passed with Contents and Metadata read only.
Publish skipped. General discovery ran 301 tests with 46 optional skips
and two historical expected failures. The Node 24.22.3 and 26.13.1 jobs
each passed six shared checks, 42 native tests, eight planner checks and
40 installed checks. All five examples, command fixtures, command and HTTP
contracts, public-content scan, six workflow compatibility checks and
actionlint passed. Older CI action pins still warned about Node 20.
The consumer logs had no such warning.

The [candidate ZIP](https://github.com/alpercandemir/undertow/actions/runs/49494545259/artifacts/16857677159)
matched GitHub SHA-256 `4f9ef31051c79af21489d84b305e07572775bc6b04a4bc75b4513be4a60d557b`.
The checksum manifest digest was `fbf73b72205959d42ed267e8f5c56a0bdbf0e9fd7f15e523dce7a147ebf4586d`.
The manifest, wheel, source archive, generated notes and standalone caller
matched the clean local build byte for byte. The first rehearsal produced
artifact 16857746226 on attempt 1.

Local macOS checks used Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1
and PyYAML 6.0.3. Final discovery ran 301 tests with no skips or unexpected
failures. Only `test_configuration_table_threshold` and
`test_threshold_assigned_inside_helper` remained expected failures. The
Session 17 baseline was 284 tests. The 17 new tests cover the Actions path.

- 53 focused Python replay, 10 reliability, 23 preparation, six workflow
  distribution, 29 adapter contract, 13 Python adapter, six coordinator,
  22 command and 24 HTTP tests passed. All three command fixtures passed.
  Python, command and HTTP each passed six shared checks.
- Node 24.24.0 and 26.9.0 each passed 42 native tests and six shared
  checks after clean locked TypeScript 5.9.3 installation. Both installed
  distributions passed all 40 tests, including the original payment report,
  invalid setup, stale evidence, unrelated assertion and both proof options.
  Five examples passed 21 pre-existing tests on each side. Four base choices
  and one head choice verified. Actionlint 1.7.12, source archive links,
  public content and whitespace checks passed.
- An additional local matrix passed nine controls per language for invalid
  configuration, no change to eligible sources, duplicate declarations,
  invalid manifests, missing imports, explicit-only cases, shared and extra
  cases, two targets and equivalent edits. With the default Python configured
  limit a finding left a later control unevaluated. The matrix used a reviewed
  limit of four to check all four cases. Command and HTTP stayed report-only.
  A sentinel confirmed no import during planning. Mixed HTTP evidence excluded
  the request body. A state-dependent difference remained unconfirmed.

Automatic coverage is bounded and signature-based. It does not trace callers,
evaluate constants or prove equivalence. Added or removed files and files beyond
the budget have no declaration denominator. A configured case can mask later
controls through its finding limit. Separate groups have separate replay
budgets. Eager verification can still reach the 15-minute job ceiling.
Use public synthetic inputs and trusted revisions only.

All eight PRs remain open as drafts on dedicated branches. No comment publisher,
decision path, writer, release, tag, merge, default branch update or pilot
change took place. Session 18 is complete. [Session 19](19-pr-feedback.md)
is ready for a separate session. Retain the preview SHAs and the v1.0 hold.
