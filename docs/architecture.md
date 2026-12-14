# Undertow architecture

Undertow runs the same Python scenario against two committed revisions and shows the first reproducible difference for each target. A reviewer decides which outcome callers should be able to rely on. The local CLI can turn that decision into a standalone pytest test.

```mermaid
flowchart LR
  A["Probe"] --> B["Replay"]
  B --> C["Confirm"]
  C --> D["Review"]
  D --> E["Verify test"]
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

Both entry points delegate comparison to `discover.py`. The local CLI also coordinates the reviewer's decision and test verification. The GitHub Action publishes evidence for later review.

```mermaid
flowchart TD
  cli["Local CLI · review.py"] -->|Commits and probe| discovery
  action["GitHub · action.yml"] -->|Commits and optional probe| discovery
  subgraph engine["Behavior replay"]
    discovery["discover.py"]
    discovery -->|Export both commits| snapshot["git_snapshot()"]
    discovery -->|JSON request| worker["run_cases.py"]
    worker -->|JSON observations| discovery
  end
  discovery --> report[("report.json and summary.md")]
  report -->|GitHub Action| publish["Job summary and artifact"]
  report -->|Local probe finding| choice["Reviewer chooses an outcome"]
  choice --> writer["write_test.py"]
  writer --> verifier["verify_test.py"]
  verifier -->|Verified by review.py| saved["Standalone pytest test"]
```

| Where to read | What it owns |
| --- | --- |
| [review.py](../actions/behavior-replay/review.py) | Resolves refs, starts discovery, prompts the reviewer and saves verified tests. |
| [Snapshot setup in discover.py](../actions/behavior-replay/discover.py#L252-L257) | Calls `git_snapshot()` to extract each commit into its own directory with `git archive`. |
| [discover.py](../actions/behavior-replay/discover.py) | Builds requests, launches workers, compares observations and writes evidence. |
| [run_cases.py](../actions/behavior-replay/run_cases.py) | Imports the target, invokes it for each input and records returns or exceptions. |
| [write_test.py](../actions/behavior-replay/write_test.py) | Checks the probe against the report and appends an assertion to the probe source. |
| [verify_test.py](../actions/behavior-replay/verify_test.py) | Uses pytest hooks to identify the outcome of the generated test on one snapshot. |
| [action.yml](../actions/behavior-replay/action.yml) | Runs discovery, exposes its status and publishes the report pair. |

## From a branch to two snapshots

For a local review, `review.py` resolves `--against` and `--head` to commits and requires exactly one merge base. Consider a feature branch that diverged from `main` at C.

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
    probe["Shared copy of probe.py"]
  end
  repo -->|Archive C| base
  repo -->|Archive E| head
  base --> b["Worker in base/"]
  probe --> b
  probe --> h["Worker in head/"]
  head --> h
  b --> compare["Compare observations"]
  h --> compare
```

The developer's checkout stays untouched. Uncommitted changes in the target repository are outside the comparison. Workers put the snapshot's `src/` and root on the import path and check that every declared `--probe-module` loaded from that snapshot. Both sides use dependencies installed in the same Python environment.

**Use trusted revisions and probes.** Workers execute project code with the permissions of the current user. Separate processes and directories do not provide a security sandbox. See the [security guidance](../SECURITY.md).

## Choosing inputs

A probe lets a developer select the caller workflow. Direct discovery lets the engine look for a narrower set of changed functions. The local review CLI requires a probe. To try direct discovery, omit the probe flags in `discover.py` or the Action.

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

Each worker reads a JSON request, runs a batch in one snapshot and writes a JSON result. Inputs in the same batch can affect one another. The coordinator repeats each batch in a fresh process, then checks whether a candidate difference still occurs when the input runs alone.

```mermaid
sequenceDiagram
  participant D as discover.py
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
    D->>D: Record the first finding for this target
  else Difference disappears
    D->>D: Try later inputs within the time budget
  end
```

The worker records small return values under `returned` and exception class names under `raised`. The coordinator compares sorted JSON representations, which distinguish `0` from `false` even when Python equality treats them as equal. A return on one side and an exception on the other can produce a finding. Inputs where both sides raise, values cannot be represented, or repeats disagree are skipped.

A worker has up to eight seconds, subject to the remaining 45-second comparison budget. The report includes notes about targets that could not be compared.

| Report status | How to interpret it |
| --- | --- |
| `observed_difference` | At least one target produced a reproducible difference. Other targets may still have notes. |
| `no_observed_difference` | Replay found no confirmed difference among the compared inputs. Other inputs may behave differently. |
| `unavailable` | Replay found no confirmed difference and could not complete a usable comparison, for example because no target qualified or an import failed. |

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

The verifier checks the failing stack frame and the value of `observed` against the recorded outcome. An unrelated assertion, failed setup, timeout or missing module cannot count as the expected failure. The CLI saves the test only when both sides meet the verification criteria. The exported test runs with pytest and the target project's dependencies.

## Evidence and storage

The CLI creates a fresh directory under `.undertow/` unless given a new `--output` directory. Replay and verification use temporary source trees. The reports, logs and verified test survive after those trees are removed.

```mermaid
flowchart TD
  probe["Probe source"] -->|SHA-256 digest| report[("replay/report.json")]
  observations["Commit IDs, input and outcomes"] --> report
  report -->|Finding| generator["write_test.py"]
  probe -->|Check against digest| generator
  generator --> draft["Temporary test"]
  draft --> verification["Two pytest runs"]
  verification --> logs["pytest-base.log and pytest-head.log"]
  verification --> record["verification.json"]
  verification -->|Verified| output["test_undertow_regression.py"]
```

The [JSON report](../evaluation/replay-examples/results/stock-feed/report.json) carries the data needed to reproduce a finding. Its companion `replay/summary.md` displays the invocation, outcomes and evidence ID. The exporter checks the probe's SHA-256 digest so edits between discovery and export cannot silently change the scenario.

Discovery writes `report.json` before `summary.md`, so an interruption can leave just the JSON report. If pytest verification fails, inspect `verification.json` and the per-side logs. The CLI writes the verification record before saving the final test.

The lower-level `write_test.py` command can generate a test from a saved report and the same probe. It performs generation only. Use `review.py` for automatic two-revision verification, or verify the generated test separately.

## GitHub Actions workflow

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
  D-->>A: Report and summary
  A->>G: Job summary
  A->>G: 14-day artifact
  G-->>M: Review evidence and download artifact
```

The Action exposes `status` for downstream steps. A difference is a review decision, so a finding alone does not fail the job. If replay cannot produce the report pair, the Action writes an unavailable summary. Keep the job ephemeral, read-only and free of secrets or persisted checkout credentials. Inputs and results appear in the published evidence.

## How the historical benchmark fits

The repository retains a [source-review engine](../actions/change-review/review_engine.py) for historical experiments. Its local rules and optional model interpretation operate separately from replay. The current replay path uses Git, Python and, for verification, pytest. It requires no model calls or API keys.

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

From the repository root on Linux or macOS, use Git, a current Python 3.11+ and pytest 8+. The [example runner](../evaluation/replay-examples/run.py) creates both commits, runs the existing suite, generates the regression test and reruns the expanded suite on each revision.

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
