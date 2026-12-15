# Replay a Python workflow on two Git revisions

> **Adapter reference.** Teams use the [GitHub Actions PR check](pull-requests.md). The commands below are for contributors reproducing or debugging a comparison.

Behavior replay compares named cases or generated inputs on two Git revisions. After CI passes, choose a public API scenario to investigate. The report accounts for each planned case and records both outcomes for every confirmed difference. A reviewer decides which behavior the contract calls for. [Click stdin regression](../evaluation/click-replay.md)

## Use the installed command

Start with the [quickstart](installation.md#first-review) or follow the [installation guide](installation.md). Run `undertow init --against main` in your project. Inspect the generated probe and configuration. For an existing trusted probe, create this [version 1 configuration](../schema/undertow-v1.schema.json) and adjust the project-relative file and declared imports.

```yaml
version: 1
name: stock
python:
  probe: ./undertow_probe.py
  modules: [stock]
max_findings: 2
```

Cases live in the probe. Initialization uses changed typed declarations and generates named numeric samples for int and float, including literal thresholds. For Decimal or lists it uses the [annotation rules](#choose-inputs). Adjust the samples to your caller. Run `undertow doctor --against main`, then `undertow review --against main --output .undertow/stock`. To verify a finding later, run `undertow export --against main --evidence .undertow/stock --expect ask`. Use a fresh review directory on each run. The installed exporter stores both proofs and omits raw pytest logs.

## Probe a public API and export a pytest test

Use a current Python 3.11+ on Linux or macOS, Git and the dependencies needed on both revisions. Install `jsonschema==4.25.1` in the interpreter running discovery, branch review or draft export. The checkout Action uses `python3 -IB` from PATH, so install it in that environment before the step. Keep `actions/`, `src/undertow/` and `protocol/v1.schema.json` together in the checkout. The [coordinator](architecture.md#components-and-entry-points) and Python adapter need no other language runtime. Use trusted revisions. The CLI exports both commits to temporary directories and executes the selected modules. For a PR, use its merge base and exact head.

For a branch review, install pytest 8+ in the same Python environment. From the Undertow checkout, run the following command with the path to the target repository and your probe.

```sh
python3 -IB actions/behavior-replay/review.py \
  --repo /path/to/project --against main --head my-feature \
  --probe path/to/probe.py --probe-module myproject.api --expect ask
```

`--head` defaults to the target repository's committed HEAD. Both refs must be available locally. The command resolves them once and compares the candidate to the merge base. It prints the first reproducible input and both outcomes by default. At the prompt, choose `base`, `head`, or `skip`. With no expectation, an interactive terminal prompts and a noninteractive run keeps the report.

Each run uses a fresh directory under `.undertow/` in the caller’s working directory. You can supply a new directory with `--output`. The `replay/` subdirectory contains the JSON evidence and Markdown summary. When you choose a side, Undertow runs the same standalone test on both snapshots. It saves `test_undertow_regression.py` if the chosen side passes and the other side fails at the generated assertion with the observed result. The per-side pytest logs and `verification.json` record the checks. A failed verification exits nonzero. The test can then run in your suite independently of Undertow.

### Read the result

Read the status together with [coverage](#coverage) and the case reasons. Replay compares sorted JSON, so a return of numeric `0` differs from boolean `false`. A finding must repeat on both sides and reproduce with that case alone.

| Replay status | Discovery exit | Example |
| --- | --- | --- |
| `observed_difference` | 0 | At least one finding, even if another case was unsupported or a later target failed. |
| `no_observed_difference` | 0 | A stable control matched. A second, unsupported result would leave the same status with partial coverage. |
| `unavailable` | 1 | No findings and a target could not be compared or a candidate failed confirmation. An unchanged control can still count toward coverage. |

`review.py` keeps that exit code for report-only reviews and skipped exports. A verification failure returns 1 even when replay found a difference. Invalid command syntax returns 2. See the [executable matrix](../CONTRIBUTING.md#replay-reliability-matrix).

Verification runs only the selected test, with project pytest configuration, conftest files and automatic plugin loading disabled. Each side has 30 seconds. Check the commit IDs, evidence ID, `expect`, `verified` and the two outcomes in `verification.json`. Only a failure at the generated assertion with the recorded opposite outcome counts as `fail`. An unrelated assertion gives `unavailable`. A timeout gives `timeout`. Run your ordinary suite with the saved test before adopting it.

### Review more than one difference

Add `--max-findings 2` to `review.py` or `discover.py` to request up to two confirmed differences per target. The default is one. The allowed range is 1–40. A probe is one target. Direct discovery applies the cap separately to each function. Findings follow target and input order. Only confirmed differences use a slot.

When several findings appear, `--expect ask` prompts for a finding number or full evidence ID before asking which outcome to keep. Enter `skip` or leave either answer blank to keep only the evidence.

For a scripted export, supply `--expect base` or `--expect head`. With several findings you must also pass one full ID from the report. For example, after a report-only run, repeat the same comparison with `--max-findings 2 --finding "$EVIDENCE_ID" --expect head`. Use the same committed revisions, probe and modules. The ID must match exactly one finding in the new run. The CLI verifies just that finding and records its ID in `verification.json`. The report keeps every confirmed difference.

### Choose inputs

A trusted, self-contained probe takes one positional argument and returns a small JSON value. For named inputs, declare `CASES` as a top-level dictionary literal in the probe file. Each key is a unique, printable name (1–80 characters). Each value is one JSON-compatible Python literal, such as `None`, `{}`, a string, or a nested list. Supply 1–40 cases, in the order you want reviewed. Reports and exported tests use the actual value. [HTTPX example](../evaluation/probes/httpx_query_params.py)

For generated inputs, annotate the argument as `int`, `float`, `Decimal` or a list of one of those types. These annotations retain their original generated-input behavior, including for older probes that use a private lookup called `CASES`. For named cases, leave the argument unannotated or give it a different annotation. Name the project modules the probe exercises with `--probe-module`. Repeat the flag for multiple modules. Undertow checks that each declared module actually loaded from that revision. Use concrete modules such as `click.testing` for packages with namespace-only parents. [Click example](../evaluation/probes/click_stdin.py)

### Compare exact commits or export a saved report

The lower-level commands accept full commit SHAs and a fresh output directory. They also work with saved reports and numeric probes from earlier runs.

```sh
python3 -IB actions/behavior-replay/discover.py \
  --repo /path/to/project --base "$BASE_SHA" --head "$HEAD_SHA" \
  --probe path/to/probe.py --probe-module myproject.cli --output .undertow/probe-run

python3 -IB actions/behavior-replay/write_test.py \
  --report .undertow/probe-run/report.json --probe path/to/probe.py \
  --expect base --output .undertow/test_behavior_regression.py
```

Choose `--expect base` when the existing behavior is the reviewed contract or `--expect head` when the new behavior is intentional. The exporter binds the test to the probe digest in the finding. Adapter v1 exchanges UTF-8 draft text and limits each request and response to 256 KiB. An invalid or oversized message cannot produce a verified test. It copies the probe and adds a pytest assertion for the chosen outcome. Use `--finding EVIDENCE_ID` when selecting from multiple findings. Run the resulting test against both revisions before adding it to your suite. [Generated example](../evaluation/results/click-probe/test_undertow_stdin.py)

`discover.py` writes `report.json` and `summary.md` directly in its output directory. A successful `write_test.py` invocation produces a **draft**. It never runs pytest or creates a verification record.

### Behavior report schema

Discovery writes [version 2](../tests/data/behavior-v2.json). The draft exporter and PR comment reader also accept [version 1](../evaluation/results/httpx-query-params/report.json), where case accounting and stored IDs can be absent. `schema_version` is an integer major version specific to behavior reports. Readers reject unknown versions. Historical reports need no rewrite.

PR comments display returned values and field names as JSON. Quotes distinguish `"0"` from `0`. In a run of spaces, every second space appears as `\u0020` so the browser cannot collapse the difference.

When migrating a reader, treat missing v1 coverage as unknown. Use the original probe bytes for export. For fresh coverage, replay the recorded commit pair into a new directory. New exception comparisons can change which case reaches the limit first.

| Fields in version 2 | Meaning |
| --- | --- |
| `kind`, `status`, `notes` | `behavior`, one of [three replay statuses](architecture.md#confirming-a-difference), and an array of diagnostic strings. |
| `base.sha`, `head.sha` | Full commit IDs in comparison order. |
| `probe_modules`, `probe_sha256` | Declared imports for a probe and the SHA-256 of the exact source bytes when planning succeeds. Direct discovery uses the module path and function in `target`. |
| `max_findings`, `coverage`, `cases` | Per-target cap, [totals and counts](#coverage), and ordered records with `target`, `index`, optional `case`, `disposition` and `reason`. A confirmed case links to its finding by `evidence_id`. |
| `findings` | An ordered array. Each entry has `target`, input `type`, `input`, `base` and `head` observations, and `evidence_id`. Probe findings include `probe_sha256` and named inputs include `case`. Numeric inputs use decimal strings or lists of strings. Named inputs use JSON values. Each observation has either `returned` or `raised`. |

The evidence ID is the lowercase SHA-256 hex digest of the finding without `evidence_id`, encoded with Python's `json.dumps(finding, sort_keys=True, separators=(",", ":")).encode("utf-8")`. This preserves v1 IDs. Neither display position nor the limit affects the ID. Use the report's commit pair alongside the ID to identify a particular comparison.

## Dispatch from GitHub Actions

For automatic reviews on trusted internal PRs, use the [PR check](pull-requests.md).
The automatic job supports an optional project `undertow.yml` and stops
at comparison. The [manual choice](pull-requests.md#select-one-finding) can
verify and commit one test on the PR branch. Leave `skip` for no action.
The older manual Python Action below is retained for historical reproduction. It accepts explicit commits, a probe and modules.

Copy the example to `.github/workflows/behavior-replay.yml` on the default branch. Add the dependencies needed by the scenario. When the candidate's CI has passed, dispatch the workflow from a reviewed branch containing the probe. Enter the full base and candidate SHAs, the path to the probe on the reviewed branch, and the project modules it uses. The candidate checkout must contain both commits. Use the local CLI if the necessary commits are in different repositories. [Manual workflow](examples/behavior-replay.yml)

Read `steps.replay.outputs.status` even when the job succeeds. The [checkout Action](../actions/behavior-replay/action.yml) appends the Markdown to the job summary and offers the report directory for upload when **both** files exist, including an unavailable comparison. If either is missing it reports `unavailable`, writes a fallback summary and skips upload. The manual example pins an older revision that emits v1. To use v2 in another repository, pin a reviewed published commit containing these changes.

Download the report and run the draft exporter with the same probe after reviewing the observed outcomes. Keep the replay job ephemeral, read-only and free of secrets and persisted checkout credentials. [Showcase run](https://github.com/alpercandemir/undertow-showcase/actions/workflows/behavior-replay.yml)

## Coverage

The input generator tries small numeric samples and repeated list values. To try direct-function discovery on a specific diff, omit the probe flags when running `discover.py`. Direct discovery examines at most twelve modified modules and six eligible functions in a flat or conventional `src/` layout, and also tries literal numeric comparison boundaries.

The terminal and `summary.md` show how much of the plan replay compared. In `report.json`, `cases` lists each target's inputs in order, with a zero-based index, optional case name, disposition and reason. The `coverage` object gives the planned, attempted and comparable totals, counts by disposition and a percentage.

**Comparable coverage** divides unchanged cases and confirmed differences by attempted cases. An attempt starts when the coordinator evaluates an input from completed batches on both revisions. Repeats and confirmation runs count only once. With zero attempts, the comparison is unavailable and the percentage is `null`.

| Disposition | Meaning | Counts toward |
| --- | --- | --- |
| `unchanged` | Stable observations match. | Attempted and comparable |
| `confirmed_difference` | The difference repeats and reproduces with the input alone. | Attempted and comparable |
| `unsupported` | A return fell outside the supported types or an observation exceeded the size limit. A valid JSON null is supported. | Attempted |
| `unstable` | A revision gave different results on repeat. | Attempted |
| `unconfirmed` | A difference disappeared or confirmation failed. Replay can try later inputs within its time budget. | Attempted |
| `unavailable` | A required batch failed or an adapter could not observe this case. Some inputs may already have run. | Planned only |
| `not_evaluated` | The coordinator reached the target's finding limit or ran out of time. A worker may already have executed these inputs in a batch. | Planned only |

In one local replay all targets share a 45-second comparison budget. The [Actions candidate](adr/0020-actions-deadlines.md) also limits the complete invocation across groups. Each discovery, batch execution or single-case confirmation gets at most eight seconds within that budget, including the snapshot copy. A confirmation that times out leaves the current input unconfirmed. Replay retains earlier findings and tries later inputs while time remains.

If one case returns the same value and another consistently changes from `ValueError` to `TypeError` even when run alone, replay reports 2 of 2 comparable with one finding. Check the planned total even at 100%. If the first of six inputs produces a finding, replay compares one of one attempted and leaves five unevaluated. Coverage is partial whenever any planned case lacks a comparison.

### Exceptions and isolation

Python replay and exported tests identify an exception by `type(error).__name__`. They ignore messages and treat identically named classes from different modules or scopes as equal. A change of class name or a switch between returning and raising in either direction can produce a finding. Replay excludes observations longer than 400 JSON characters instead of truncating names. Module loading failures and `ImportError` (including missing dependencies during a call) make a batch unavailable. This also excludes APIs that deliberately raise `ImportError`. Failed pytest setup or imports prevent verification.

Each repeat batch and each single-case confirmation starts in a fresh process with its own copy of the committed files and probe. Cases within a batch still share memory and files. If an earlier case creates a file that a later difference depends on, replay marks that difference `unconfirmed` and tries later candidates within the time budget. Each verification side also gets a fresh snapshot and test copy.

Use trusted code. Resetting these directories leaves external effects such as writes outside the snapshots, database changes and network requests untouched. See the [security guidance](../SECURITY.md).
