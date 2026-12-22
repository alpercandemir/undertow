# Replay Python calls on two Git revisions

Use a probe when no test makes the call you care about. A probe calls your code with named inputs, and Undertow compares what it returns on two commits. Start with the [install guide](installation.md#first-review). This page explains probes, results and reports. The sections on [results](#read-the-result) and [coverage](#coverage) apply to every adapter.

## Choose inputs

A probe is a self-contained Python file with a function `probe` that takes one positional argument and returns a small JSON value.

- **Named inputs.** Declare `CASES` as a top-level dictionary literal with 1–40 entries, in review order. Names are unique, printable and 1–80 characters long. Values are JSON-compatible literals such as `None`, `{}`, a string or a nested list. [HTTPX example](../evaluation/probes/httpx_query_params.py)
- **Generated inputs.** Annotate the argument as `int`, `float`, `Decimal` or a list of one of them, and leave out `CASES`. Undertow tries small numbers and literal thresholds from the change.
- **Modules.** List every project module the probe exercises under `modules`. Undertow checks that each one loaded from the commit under review. Use concrete modules such as `click.testing` for packages whose parent is only a namespace.

A probe is one target. Python stops after one finding by default. Raise `max_findings` (up to 40) to see later ones.

## Read the result

Undertow compares typed values, so `0` differs from `False`. A finding must repeat on both sides and reproduce with that input alone.

| Replay status | Exit | Meaning |
| --- | --- | --- |
| `observed_difference` | 0 | At least one finding. Other cases may have gaps. |
| `no_observed_difference` | 0 | Something was compared and nothing differed. Check for unsupported cases. |
| `unavailable` | 1 | No finding, and a target could not be compared. |

An exception is identified by its class name. Messages are ignored, and classes with the same name in different modules count as equal. `ImportError`, a missing dependency or a module that fails to load makes the batch unavailable. Results longer than 400 JSON characters are left out instead of being cut.

An exported test runs alone, without the project's pytest configuration, conftest files or plugins. Run it with your ordinary suite before you commit it.

## Coverage

**Comparable coverage** divides unchanged cases and confirmed differences by attempted cases. Repeats and confirmation runs count once. Zero attempts give no percentage. Always compare with the planned total too: if the first of six inputs gives a finding and the limit is one, coverage is 100% of one attempt and five inputs were never tried.

| Disposition | Meaning | Counts toward |
| --- | --- | --- |
| `unchanged` | Stable observations match. | Attempted and comparable |
| `confirmed_difference` | The difference repeats and reproduces with the input alone. | Attempted and comparable |
| `unsupported` | A result has an unsupported type or is too large. | Attempted |
| `unstable` | A revision gave different results on repeat. | Attempted |
| `unconfirmed` | The difference did not reproduce alone, or confirmation failed. | Attempted |
| `unavailable` | The batch failed, or the adapter could not observe this case. | Planned only |
| `not_evaluated` | The finding limit or the time limit came first. | Planned only |

## Time limits and isolation

One local review has 45 seconds for all comparisons. Each batch and each single-input confirmation gets at most eight seconds, including the copy of the project. Each side of a verification gets 30 seconds. Pull request reviews have [further limits](architecture.md#deadlines).

Every batch and confirmation starts in a fresh process with its own copy of the committed files. Inputs within a batch share memory and files, which is why a finding must also reproduce alone. Effects outside the copy, such as database changes and network requests, are not reset. See the [security guidance](../SECURITY.md).

## Behavior report schema

`report.json` has an integer `schema_version` that belongs to this report kind alone. Python reviews write [version 2](../tests/data/behavior-v2.json). Readers also accept [version 1](../evaluation/results/httpx-query-params/report.json), where case records and IDs can be absent, and reject unknown versions.

| Fields | Meaning |
| --- | --- |
| `kind`, `status`, `notes` | `behavior`, a status from the table above, and diagnostics |
| `base.sha`, `head.sha` | Full commit IDs |
| `probe_modules`, `probe_sha256` | Declared modules and the hash of the probe |
| `max_findings`, `coverage`, `cases` | The limit, the totals, and one ordered record per input with its disposition and reason |
| `findings` | For each finding the target, input, both observations and `evidence_id`. An observation has either `returned` or `raised`. |

The evidence ID is the lowercase SHA-256 of the finding without `evidence_id`, encoded with `json.dumps(finding, sort_keys=True, separators=(",", ":")).encode("utf-8")`. Position and limits do not affect it. Read it together with the commit pair.

## Checkout scripts

The scripts in [`actions/behavior-replay/`](../actions/behavior-replay/) do the same work from a source checkout and reproduce earlier reports. They need `jsonschema==4.25.1`, and pytest 8 or later to verify a test.

- `review.py` compares a branch with its merge base and can verify a test. It accepts `--repo`, `--against`, `--head`, `--probe`, `--probe-module`, `--max-findings`, `--finding`, `--expect` and `--output`.
- `discover.py` compares two full commit IDs. Without a probe it tries changed functions directly, for at most twelve modules and six functions.
- `write_test.py` turns a saved report into an unverified draft. It never runs pytest.

[Contributing](../CONTRIBUTING.md#reproduce-a-python-review) has a complete example. The [checkout Action](../actions/behavior-replay/action.yml) and its [manual workflow](examples/behavior-replay.yml) remain for callers that pin them.

## Replay an HTTPX query change

An [HTTPX refactor](https://github.com/encode/httpx/pull/3364) changed no tests. The [existing suite passed on both commits](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/evaluation/benchmark.md#what-the-probes-added) in a retrospective run that excluded external network tests. Would you expect this request to keep `?a=1`?

```python
httpx.Request("GET", "https://example.invalid/?a=1", params={})
```

Our [probe](../evaluation/probes/httpx_query_params.py) varied only `params`. Here’s the resulting path and query.

| `params` | Before the refactor | After the refactor |
| --- | --- | --- |
| `None` | `/?a=1` | `/?a=1` |
| **`{}`** | **`/?a=1`** | **`/`** |
| `{"page": "2"}` | `/?a=1&page=2` | `/?page=2` |

**An empty dictionary now clears the query.** We chose to keep that behavior. Undertow generated a [standalone pytest test](../evaluation/results/httpx-query-params/test_undertow_regression.py) and [ran it on both commits](../evaluation/results/httpx-query-params/verification.json). It failed before the refactor and passed after it. HTTPX later [added its own test for the same behavior](https://github.com/encode/httpx/pull/3440).

### Try it locally

Use a fresh [Undertow environment](installation.md#install-for-your-project) without credentials. [Replay runs code from both commits](../SECURITY.md). Install the HTTPX dependencies and check out the refactor. Its first parent is the version we want to compare.

```sh
python -m pip install 'httpcore==1.0.9' 'anyio==4.9.0'
demo=$(mktemp -d)
git clone --quiet --no-checkout https://github.com/encode/httpx.git "$demo/httpx"
cd "$demo/httpx"
git checkout --quiet --detach 3f76571d3429497c4ee4ecf5d8bc034b6f765957
```

Save this as `undertow.yml` in the HTTPX root. The module list tells Undertow which imports to check against each commit.

```yaml
version: 1
name: query
python:
  probe: ./undertow_probe.py
  modules: [httpx._models]
```

Save this as `undertow_probe.py` beside it. The probe builds a request and returns its URL without sending it. You can write it before you know which result to keep.

```python
"""Observe how request construction handles an existing query string."""

import httpx


CASES = {
    "Use the URL as supplied": None,
    "Empty query parameters": {},
    "Supply a replacement query": {"page": "2"},
}


def probe(params):
    request = httpx.Request("GET", "https://example.invalid/?a=1", params=params)
    return str(request.url)
```

Python replay normally stops at the first confirmed difference. Here `--max-findings 2` lets you see both. At the prompts, choose **`1`** for the empty dictionary, then **`head`** to keep the new behavior.

```sh
undertow doctor
undertow review --max-findings 2 --output .undertow/query
undertow export --evidence .undertow/query --expect ask --output .undertow/keep
```

Look for `base fail · head pass`. Open `.undertow/keep/test_undertow_regression.py` to see the assertion.
