# Undertow architecture

Undertow runs the same reviewed scenario against two committed revisions and shows reproducible differences in input order. Python replay defaults to the first finding for each target. [Command replay](command-replay.md) defaults to 40 so later controls remain visible. A reviewer selects a finding and decides which outcome callers should be able to rely on. The installed command and the Python and native JavaScript checkouts can verify that choice as a standalone pytest or node:test file.

```mermaid
flowchart LR
  A["Probe"] --> B["Repeat both batches"]
  B --> C["Confirm differences alone"]
  C --> D["Report status and coverage"]
  D -->|Finding selected| E["Review outcomes"]
  E -->|Base or head| F["Verify one test"]
  E -->|Skip| G["Keep evidence"]
```

This walkthrough follows a stock listing from the API call to the exported test. For command options, see the [replay guide](behavior-replay.md). For the files you can inspect after a failed run, see [Evidence and storage](#evidence-and-storage).

## A change the existing tests missed

Two units are in stock and both are reserved. What should a buyer see? The [original feed](../evaluation/replay-examples/stock-feed/source/stock_feed.py) computes `max(on_hand - reserved, 0)`. A [refactor](../evaluation/replay-examples/stock-feed/candidate.patch) computes `remaining > 0 and remaining`. When nothing remains, the second expression returns `False`.

```mermaid
flowchart TD
  input["Two units in stock, two reserved"]
  input --> base["Base feed returns numeric 0"]
  input --> head["Head feed returns boolean false"]
  base --> sold["Listing shows Sold out"]
  head --> check["Listing shows Check availability"]
  sold --> diff["Probe captures both the feed and the listing"]
  check --> diff
```

All four [existing tests](../evaluation/replay-examples/stock-feed/source/existing_tests.py) pass on both commits. Python considers `False == 0` true, so a dictionary comparison misses the type change. The sold-out listing test supplies its own numeric response, bypassing the real feed.

The [probe](../evaluation/replay-examples/stock-feed/probe.py) connects the two calls. It describes what to observe and leaves the expected result open.

```python
import json

from stock_feed import inventory_response, listing_text


def probe(reservations: int) -> dict:
    payload = inventory_response(on_hand=2, reserved=max(0, reservations))
    return {"feed": json.loads(payload), "listing": listing_text(payload)}
```

## Components and entry points

The [installed entry point](../src/undertow/cli.py) exposes init, doctor, review and export. [Onboarding](../src/undertow/onboarding.py) uses committed declarations and adapter checks. The [workflow](../src/undertow/workflow.py) validates one configuration, resolves the pair once per invocation and delegates to the existing report producers. The wheel carries the same protocol and configuration schemas alongside the package, plus worker scripts and native runtime files. The compiler install remains local to the native adapter. Package version 0.10.0 is independent of protocol v1, configuration v1 and report schemas.

The [checkout scripts](../actions/behavior-replay/) locate `src/` relative to their own files, including under `python3 -IB`. Branch review and exact-SHA discovery share the same comparison path. The Action calls the exact-SHA entry point. The adapter client validates [v1 files](adapters.md) separately from the stored behavior report.

```mermaid
flowchart TD
  command["Reviewed undertow.yml"] --> core
  cli["Branch review"] --> core["Coordinator"]
  action["Action or exact SHAs"] --> core
  core --> git["Git snapshots"]
  core --> client["Protocol v1 client"]
  client <-->|One request and response per process| worker["Python adapter"]
  client <-->|Execute only| program["Command adapter"]
  client <-->|Execute only| http["Local HTTP adapter"]
  http --> service["Loopback service per case"]
  client <-->|Replay, discover, generate and verify| native["JavaScript and TypeScript adapter"]
  native --> node["Node process per case"]
  core --> report[("Report and summary")]
  report -->|Action| publish["Job summary and artifact"]
  report -->|Selected finding and side| draft["Generate draft through adapter"]
  draft -->|Verified export requested| proofs["Verify through adapter on both snapshots"]
  proofs --> decision{"Coordinator accepts both proofs?"}
  decision -->|Yes| saved["Standalone test"]
  decision -->|No| logs["Diagnostics only"]
```

| Where to read | What it owns |
| --- | --- |
| [Git](../src/undertow/git.py) | Resolve refs and the merge base, list modified files and extract pristine trees. |
| [Coordinator](../src/undertow/coordinator.py) | Isolate calls, budget time, repeat batches, confirm cases and gate saving on both proofs. |
| [Protocol](../src/undertow/protocol.py) and [domain](../src/undertow/domain.py) | Validate frames, identities and ordering, compare typed evidence and check proofs. |
| [Reports](../src/undertow/reports.py) | Coverage, stable hashes, supported report versions, selection and summary formatting. |
| [Command checkout](../actions/behavior-replay/command.py) and [configuration](../src/undertow/command/config.py) | Validate a single reviewed file and explicit settings, then submit a named v1 scenario. [CLI](../src/undertow/command/cli.py) saves a command report and summary. |
| [Command worker](../src/undertow/command/worker.py) | Prepare each batch, isolate cases, [bound child processes](../src/undertow/command/process.py) and [select exit fields](../src/undertow/command/runtime.py). |
| [HTTP checkout](../actions/behavior-replay/http_replay.py) and [worker](../src/undertow/http/worker.py) | Share command validation, preparation and process cleanup. The [runtime](../src/undertow/http/runtime.py) owns the listener and fixtures. The [client](../src/undertow/http/client.py) performs requests and selects public fields. |
| [Native checkout](../actions/behavior-replay/javascript.py) and [CLI](../src/undertow/javascript/cli.py) | Read the same configuration format, present native reports, write editable suggestions and submit the selected expectation for export. |
| [Native worker](../src/undertow/javascript/worker.py) | Validate v1, [discover exports](../src/undertow/javascript/discover.mjs), [build TypeScript](../src/undertow/javascript/build.mjs) and [invoke functions](../src/undertow/javascript/invoke.mjs) in isolated Node processes. |
| [Native exporter](../src/undertow/javascript/export.py) and [reporter](../src/undertow/javascript/reporter.mjs) | Generate one self-contained ES module and check the node:test events for one revision. |
| [Python commands](../src/undertow/python/cli.py) and [branch review](../src/undertow/python/review.py) | Adapt CLI options to the coordinator and present results. [Evidence mapping](../src/undertow/python/evidence.py) preserves Python report fields and IDs. |
| [Python worker](../src/undertow/python/worker.py) | Handle the v1 operations. [Discovery](../src/undertow/python/discovery.py) owns syntax and inputs. [Runtime](../src/undertow/python/runtime.py) owns imports, provenance, calls, conversions and display. |
| [Exporter](../src/undertow/python/export.py) and [verifier](../src/undertow/python/verification.py) | Generate probe-bound source and identify the observed result at the generated pytest assertion. |
| [Action](../actions/behavior-replay/action.yml) | Run discovery and publish the status and evidence pair. |

## Local HTTP replay

The [order workflow](http-replay.md) sends a sequence as one v1 case. Each batch gets a fresh copy of the Git archive and runs preparation there. The HTTP worker starts each case in its own copy of that build. It supplies a new fixture directory and [inherited loopback listener](adr/0008-local-http-listener.md). After readiness, the client makes ordered requests to that listener. A failed step makes the whole case unavailable. Only completed sequences yield an ordered array of status codes and selected response fields.

The adapter removes ignored fields before the coordinator compares repeated observations or confirms a difference. Confirmation starts a new service and runs the entire sequence from its first step. The HTTP checkout saves an execution-only report and summary. Its evidence IDs cover the saved scenario and case identities, revision pair and typed observations. Request fixtures and service commands contribute through digests.

## JavaScript and TypeScript replay

The [native guide](javascript-replay.md) follows one query through two revisions. The CLI sends a module path, export name and positional argument lists through the same adapter client as other integrations. The coordinator handles the deadlines, fresh archives, repeats, confirmation and evidence IDs. A small Python bridge validates frames and uses the command adapter's process controls. Node handles loading, invocation and [lossless values](../src/undertow/javascript/values.mjs). Application logs stay off the result channel.

For TypeScript, each execution starts with an empty output directory. The selected revision supplies all TypeScript sources and the adapter supplies a locked transpiler. Each case gets a copy of just that output. For JavaScript each case gets a filtered copy of the selected source tree. Module resolution checks apply to both. A synchronous throw and a rejected promise with the same Error constructor have distinct v1 `raised` strings. Missing modules and worker failures leave gaps in coverage.

Discovery compares the two archives without running project code. Its suggestions need review. The checkout writes a discovery record separately from replay evidence. For [native export](javascript-replay.md#keep-one-behavior), the checkout selects a finding from a fresh comparison. Its canonical ID covers the invocation, case, two commits and two observations. The worker checks that ID before generation. The draft embeds the same invocation and value checks used by replay. A TypeScript target resolves to the emitted module in a new build for each revision.

The coordinator extracts both commits again. On each side the worker regenerates the draft, requires exact equality and executes a separate copy under [node:test](adr/0007-native-test-runner.md). Application output stays separate from the reporter file. The worker checks the test identity, runner summaries, exit, error origin and expected value. Only the generated assertion can supply an actual observation. The shared coordinator compares that observation with the finding and checks both proofs before saving. The native verification record retains the proofs and rejection diagnostics. Draft-only export ends after generation.

## Command replay

The [checkout guide](command-replay.md) uses the same merge base, pristine archives, protocol client, repeat checks, isolated confirmations and coverage calculation as Python replay. The coordinator accepts a count of two to five runs per revision. It compares every run on each side with the first. Runtime-specific preparation and projection into a v1 exit observation happen inside the command adapter.

For the [shipping example](../examples/command-replay/c/), the worker compiles the selected revision before copying the prepared tree for 49, 50 and 51. Each input starts a new process in its own directory. At 50 the free-shipping rule changes. Confirmation rebuilds each revision and runs only 50. The [command report](command-replay.md#read-the-evidence) retains both exits and the identity of the shared definition. The workflow stops at evidence because the adapter advertises only execution.

The rest of this walkthrough follows Python probe replay and pytest verification.

## From a branch to two snapshots

For a local review, the Git helper resolves `--against` and `--head` to commits and requires exactly one merge base. Consider a feature branch that diverged from `main` at C.

```mermaid
gitGraph
  commit id: "A"
  commit id: "B"
  commit id: "C" tag: "BASE"
  branch my-feature
  checkout my-feature
  commit id: "D"
  commit id: "E" tag: "HEAD"
  checkout main
  commit id: "F"
  commit id: "G"
```

The CLI compares **C with E**. This excludes the independent changes F and G on `main`. The lower-level discovery command and the Action accept exact commit IDs, so their callers supply the comparison base.

```mermaid
flowchart TD
  repo[("Target Git repository")]
  subgraph temp["Temporary replay directory"]
    base["base/ at C"]
    head["head/ at E"]
    probe["Reviewed probe source"]
  end
  repo -->|Archive C| base
  repo -->|Archive E| head
  base -->|Fresh copy| b["Base worker"]
  probe -->|Own copy| b
  probe -->|Own copy| h["Head worker"]
  head -->|Fresh copy| h
  b --> compare["Compare observations"]
  h --> compare
```

Git replacement refs are disabled for revision resolution, change listing and extraction. Snapshots use Git archive rules, including export-ignore and export-subst. Check those attributes when reproducing observations. The developer's checkout stays untouched. Uncommitted changes in the target repository are outside the comparison. Workers put the snapshot's `src/` and root on the import path and check that every declared `--probe-module` loaded from that snapshot. Both sides use dependencies installed in the same Python environment.

**Use trusted revisions and probes.** Workers execute project code with the permissions of the current user. Separate processes and directories do not provide a security sandbox. See the [security guidance](../SECURITY.md).

## Choosing inputs

A probe lets a developer select the caller workflow. Direct discovery lets the engine look for a narrower set of changed functions. The checkout branch review script requires a probe. Installed Python initialization uses the same AST target rules to write an editable forwarding probe. Integer and float suggestions retain threshold inputs as named cases. Decimal and list probes retain generated annotations. To try direct discovery, omit the probe flags in `discover.py` or the Action.

```mermaid
flowchart TD
  start{"Probe supplied?"}
  start -->|Yes| kind{"Numeric type?"}
  kind -->|Yes| generated["Generate numeric or list inputs"]
  kind -->|No| named["Read named inputs from CASES"]
  start -->|No| diff["Inspect modified Python files"]
  diff --> ast["Compare function bodies in the syntax trees"]
  ast --> eligible["Select eligible functions"]
  eligible --> generated
  named --> batch["Build a batch for each target"]
  generated --> batch
```

- **Generated probe inputs.** The stock-feed probe accepts `int`, so Undertow tries values including `0`, `1`, `-1` and `2`. Supported annotations are `int`, `float`, `Decimal` and lists of those types. These annotations take precedence over `CASES`.
- **Named probe inputs.** The [HTTPX probe](../evaluation/probes/httpx_query_params.py) supplies a literal `CASES` dictionary with `None`, `{}` and a replacement query. The worker passes each value to `probe(params)` in declaration order.
- **Direct discovery.** Undertow examines up to 12 modified modules and selects up to six changed public, top-level, undecorated functions with one supported argument on both revisions. For scalar arguments it also samples around numeric comparisons. A threshold of `total >= 100` can yield `99`, `100` and `101`.

The stock-feed function takes two arguments, so direct discovery finds no eligible target in that example. The probe fixes the stock level at two and varies the reservation count.

## Confirming a difference

Execution, preparation and verification use a neutral project directory name under a fresh temporary parent. This keeps the comparison side out of the working directory name. Equal observations on one commit can serve as a control. Divergent observations of the same SHA are unconfirmed and cannot become findings.

The coordinator copies a pristine tree for each call. A worker reads one JSON request, runs in that copy and writes its response to a separate file. The client checks the revision, scenario and ordered case IDs before releasing any observations. Inputs in the same batch can affect one another. Each repeat and single-input confirmation starts with a fresh process, project files and probe copy. The coordinator removes the worker directory after completion or timeout. External files and services can still carry state across runs.

```mermaid
sequenceDiagram
  participant D as Coordinator
  participant B as Base workers
  participant H as Head workers
  loop Twice, each in a fresh process
    D->>B: Run the complete batch
    B-->>D: Outcomes in input order
  end
  loop Twice, each in a fresh process
    D->>H: Run the complete batch
    H-->>D: Outcomes in input order
  end
  Note over D: Find a stable difference
  D->>B: Run probe(2) alone
  B-->>D: Numeric zero and Sold out
  D->>H: Run probe(2) alone
  H-->>D: Boolean false and Check availability
  alt Both results match their batch observations
    D->>D: Record the finding and check the per-target limit
  else Difference disappears
    D->>D: Try later inputs within the time budget
  end
```

The worker records small return values under `returned`, exception class names under `raised` and unsupported results under `unsupported`. The coordinator compares sorted JSON representations, which distinguish `0` from `false` even when Python equality treats them as equal. Stable exceptions with the same class name compare unchanged. Different names and transitions between returns and exceptions require confirmation. See [exception identity and import failures](behavior-replay.md#exceptions-and-isolation). [Case coverage](behavior-replay.md#coverage) accounts for every planned input, including those left after reaching the [finding limit](behavior-replay.md#review-more-than-one-difference).

A worker has up to eight seconds including the file copy, subject to the remaining 45-second comparison budget. The report includes notes about targets that could not be compared.

| Report status | How to interpret it |
| --- | --- |
| `observed_difference` | At least one target produced a reproducible difference. Other targets may still have notes. |
| `no_observed_difference` | Each selected target had a comparable case and no target reported a problem in `notes`. Unsupported or unstable cases can still leave partial coverage. |
| `unavailable` | No findings and either no eligible target or a target diagnostic. A rejected difference that depends on an earlier case can leave an unchanged control and an unavailable comparison. |

## Choosing and verifying a regression test

The reviewer chooses `base` to preserve an existing contract, `head` to preserve an intentional change, or `skip` to keep only the evidence. For the stock listing, choosing `base` preserves “Sold out.” For the [HTTPX query example](../evaluation/results/httpx-query-params/test_undertow_regression.py), choosing `head` preserves the new behavior of clearing the query.

```mermaid
flowchart TD
  review{"Which outcome should the test keep?"}
  review -->|Skip| evidence["Keep replay evidence"]
  review -->|Base| old["Expect the original result"]
  review -->|Head| new["Expect the candidate result"]
  old --> digest{"Probe matches the report?"}
  new --> digest
  digest -->|No| reject["Stop generation"]
  digest -->|Yes| generate["Copy the probe and append an assertion"]
  generate --> run["Run pytest on two fresh snapshots"]
  run --> check{"Both results verified?"}
  check -->|Yes| save["Save test_undertow_regression.py"]
  check -->|No| logs["Keep diagnostics and exit with an error"]
```

The [generated stock-feed test](../evaluation/replay-examples/results/stock-feed/regression.py) calls `probe(2)` and compares the result with `{"feed": {"available": 0}, "listing": "Sold out"}` using sorted JSON. It passes on base and fails on head.

Each side runs its own copy of the draft against a freshly extracted revision. The verifier checks the failing stack frame and serializes `observed` before teardown can mutate it. It still requires clean teardown and matching draft bytes after pytest. The coordinator checks that value against the recorded outcome and binds both proofs to the revisions, finding, assertion and exact draft bytes. An unrelated assertion, failed setup, timeout or missing module cannot count as the expected failure. The CLI saves the test only when both sides meet the verification criteria. The exported test runs with pytest and the target project's dependencies.

## Evidence and storage

Installed review writes report.json and summary.md at its output root. The [receipt](adr/0009-installed-review.md) binds those report bytes, effective settings and revisions for later selection. [Evidence validation](../src/undertow/evidence.py) checks the ordered case links, selected inputs and commit pair. Export reuses generation and two-sided verification, with proofs in a separate output directory. Draft-only requests bypass verification. The diagram below shows the original Python checkout layout.

The Python checkout CLI creates a fresh directory under `.undertow/` unless given a new `--output` directory. Replay and verification use temporary source trees. The reports, logs and verified test survive after those trees are removed.

```mermaid
flowchart TD
  probe["Probe source"] -->|SHA-256 digest| report[("replay/report.json")]
  observations["Commit IDs, input and outcomes"] --> report
  report -->|Selected evidence ID| generator["Python adapter · generate"]
  probe -->|Check against digest| generator
  generator --> draft["Temporary test"]
  draft --> verification["Two pytest runs"]
  verification --> logs["pytest-base.log and pytest-head.log"]
  verification --> record["verification.json"]
  verification -->|Verified| output["test_undertow_regression.py"]
```

The [version 2 report](behavior-replay.md#behavior-report-schema) links confirmed cases to findings by evidence ID. Its companion `replay/summary.md` displays each invocation, both outcomes and the ID. The exporter checks the probe's SHA-256 digest so edits between discovery and export cannot silently change the scenario. The selected ID identifies the draft and the observations used for verification. The [saved stock-feed example](../evaluation/replay-examples/results/stock-feed/report.json) uses the supported v1 format.

Discovery writes `report.json` before `summary.md`, so an interruption can leave just the JSON report. If pytest verification fails, inspect `verification.json` and the per-side logs. The CLI writes the verification record before saving the final test.

The lower-level `write_test.py` command can generate a test from a saved report and the same probe. It performs generation only. Use `review.py` for automatic two-revision verification, or verify the generated test separately.

## GitHub Actions workflow

The [automatic PR example](pull-requests.md) runs the installed CLI with the target branch's scenario and the event's exact PR head. It retains all three CLI files for local export. The diagram below describes the separate manual Python Action.

The [manual workflow example](examples/behavior-replay.yml) checks out the candidate with its history and gets the reviewed probe from the workflow revision. The runner needs the project dependencies for both commits.

```mermaid
sequenceDiagram
  actor M as Maintainer
  participant W as Workflow
  participant A as Action
  participant D as discover.py
  participant G as GitHub
  M->>W: Dispatch replay
  W->>W: Check out code and probe
  W->>A: Repo and inputs
  A->>D: Compare commits
  D-->>A: Discovery exit and available files
  alt Both report.json and summary.md exist
    A->>G: Append summary and upload pair for 14 days
    A-->>W: Replay status
    G-->>M: Review evidence and download artifact
  else Either file missing
    A->>G: Fallback summary only
    A-->>W: unavailable
  end
```

This diagram describes the [checkout Action](../actions/behavior-replay/action.yml). The manual example still pins a v1 producer. A successful replay step can expose any of the three statuses, including `unavailable`. The local [reliability matrix](../CONTRIBUTING.md#replay-reliability-matrix) checks the step outputs and upload path. Keep the job ephemeral, read-only and free of secrets or persisted checkout credentials. Inputs and results appear in the published evidence.

## How the historical benchmark fits

The repository retains a [source-review engine](../actions/change-review/review_engine.py) for historical experiments. Its local rules and optional model interpretation operate separately from replay. The Python probe path uses Git, Python and, for verification, pytest. It requires no model calls or API keys.

```mermaid
flowchart TD
  revisions["Two Git revisions"]
  revisions --> source["Historical source review"]
  revisions --> runtime["Behavior replay"]
  source --> rules["Local rules and caller tracing"]
  source --> model["Optional model interpretation"]
  rules --> inferred["Inferred changes"]
  model --> inferred
  runtime --> execute["Execute the same inputs"]
  execute --> observed["Reproduced differences"]
  observed -->|Reviewer chooses an outcome| test["Verified regression test"]
```

In the [retrospective Click and HTTPX benchmark](../evaluation/benchmark.md#what-the-probes-added), direct discovery found no eligible target in 21 comparisons. Four reusable probes reproduced differences in five comparisons. One revealed a material effect absent from the original PR description and tests. The sample illustrates why choosing a caller workflow matters. It does not measure the time saved in live reviews.

## Run the walkthrough

From the repository root on Linux or macOS, use Git, a current Python 3.11+, pytest 8+ and jsonschema 4.25.1. The [example runner](../evaluation/replay-examples/run.py) creates both commits, runs the existing suite, generates the regression test and reruns the expanded suite on each revision.

```sh
examples=$(mktemp -d)
python3 evaluation/replay-examples/run.py --case stock-feed --output "$examples/stock"
```

| What to check | Base | Head |
| --- | --- | --- |
| Existing tests | 4 passed | 4 passed |
| Listing for `probe(2)` | Sold out | Check availability |
| Exported test with `base` selected | Pass | Fail |

To follow the local CLI through the same example, reuse the repository the runner left at the candidate commit. Its parent is the baseline.

```sh
python3 -IB actions/behavior-replay/review.py \
  --repo "$examples/stock/stock-feed/project" --against 'HEAD^' --head HEAD \
  --probe evaluation/replay-examples/stock-feed/probe.py --probe-module stock_feed \
  --expect base --output "$examples/review"
cat "$examples/review/verification.json"
```

Look for `"verified": true`, `"base": "pass"` and `"head": "fail"`. To explore edge cases such as an unrelated assertion or a difference that depends on earlier inputs, run the [replay regression tests](../tests/test_behavior_replay.py).

```sh
python3 -B -m unittest discover -s tests -p 'test_behavior_replay.py' -v
```
