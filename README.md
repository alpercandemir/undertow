<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

Undertow shows what changed for callers even when the tests pass. It replays the same inputs on two Git commits and confirms each difference in isolation. You decide which behavior to keep.

[Try the CLI](#first-review) · [Choose a workflow](#choose-a-workflow) · [Review your branch](#review-your-branch)

<a id="what-changed-in-httpx"></a>

## 1,425 tests passed. Where did the query string go?

An [HTTPX refactor](https://github.com/encode/httpx/pull/3364) changed no tests. The [existing suite passed on both commits](evaluation/benchmark.md#what-the-probes-added) in a retrospective run that excluded external network tests. Would you expect this request to keep `?a=1`?

```python
httpx.Request("GET", "https://example.invalid/?a=1", params={})
```

Our [probe](evaluation/probes/httpx_query_params.py) varied only `params`. Here’s the resulting path and query.

| `params` | Before the refactor | After the refactor |
| --- | --- | --- |
| `None` | `/?a=1` | `/?a=1` |
| **`{}`** | **`/?a=1`** | **`/`** |
| `{"page": "2"}` | `/?a=1&page=2` | `/?page=2` |

**An empty dictionary now clears the query.** We chose to keep that behavior. Undertow generated a [standalone pytest test](evaluation/results/httpx-query-params/test_undertow_regression.py) and [ran it on both commits](evaluation/results/httpx-query-params/verification.json). It failed before the refactor and passed after it. HTTPX later [added its own test for the same behavior](https://github.com/encode/httpx/pull/3440).

<details>
<summary><strong>Replay all three HTTPX calls and choose a test to keep</strong></summary>

The probe defines the inputs and what to observe. You can write it before you know what the result should be.

```python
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

From the Undertow checkout on Linux or macOS, use Git and a [current Python 3.11+](docs/installation.md) with venv and pip. This downloads HTTPX’s history, installs dependencies in a temporary environment and runs the two commits. [Use trusted code in a disposable environment without credentials.](SECURITY.md)

Python replay normally stops at the first confirmed difference. Here `--max-findings 2` lets you see both. At the prompts, choose **`1`** for the empty dictionary, then **`head`** to keep the new behavior.

```sh
demo=$(mktemp -d)
git clone --quiet --bare https://github.com/encode/httpx.git "$demo/httpx.git"
python3 -m venv "$demo/venv"
"$demo/venv/bin/python" -m pip install -q 'httpcore==1.0.9' 'anyio==4.9.0' 'pytest==8.3.5' 'jsonschema==4.25.1'
"$demo/venv/bin/python" -IB actions/behavior-replay/review.py \
  --repo "$demo/httpx.git" --against 6f9b50990dad9645a6f9dc0e1eb90af0a6474c3b \
  --head 3f76571d3429497c4ee4ecf5d8bc034b6f765957 \
  --probe evaluation/probes/httpx_query_params.py --probe-module httpx._models \
  --max-findings 2 --expect ask --output "$demo/review"
```

Look for `pytest: base fail · head pass`. Open `$demo/review/test_undertow_regression.py` to see the assertion.

</details>

## First review

In Python, `False == 0` is true. A JSON client can tell them apart. Try a one-line change to a stock count and see [what it can mean for a shopper](#run-the-examples).

Start in the Undertow source root on Linux or macOS with Git, cp and a current Python 3.11+ with venv, pip and `tarfile.data_filter`. This installs the local CLI and creates a temporary shop with two commits. [Replay runs both commits with your permissions.](SECURITY.md) Use trusted code and public inputs in a disposable environment without credentials.

```sh
demo=$(mktemp -d)
python3 -m venv "$demo/venv"
. "$demo/venv/bin/activate"
python -m pip install -q '.[pytest]'

git init -q --template= "$demo/shop"
cd "$demo/shop"
git config user.name Demo
git config user.email demo@example.invalid
echo 'def stock(n: int): return n' > stock.py
git add stock.py
git commit -qm numeric
echo 'def stock(n: int): return n or False' > stock.py
git commit -qam boolean
```

Let Undertow suggest inputs for the changed function. Inspect them, check the setup and compare the commits. The generated files are uncommitted, so a warning about the working tree is expected.

```sh
undertow init
cat undertow.yml undertow_probe.py
undertow doctor
undertow review --max-findings 2 --output .undertow/stock
```

`--max-findings 2` lets the review continue past the first difference. Five of the six inputs match. Only zero changes.

```text
Input: probe(0)
base: {"returned": 0}
head: {"returned": false}
```

The shop promises a number, so keep the original behavior (`base`).

```sh
undertow export --evidence .undertow/stock --expect base --output .undertow/keep
```

Look for **`base pass · head fail`**. Undertow saves `.undertow/keep/test_undertow_regression.py` only after it passes on the chosen commit and fails at its own assertion with the recorded value on the other. Use `--expect head` to keep an intentional change, or stop after review to keep just the evidence.

## Choose a workflow

The [installed CLI](docs/installation.md) uses Python and local Git history for every workflow. Install the dependencies needed by both revisions.

| Workflow | What changes in the example | What you need | Verified export |
| --- | --- | --- | --- |
| [Python](docs/behavior-replay.md) | Stock count `0` → `false` | A supported typed function or a probe | pytest via `.[pytest]` |
| [JavaScript](docs/javascript-replay.md) | Empty options clear `?page=2` | Node.js 24 or 26, [locked TypeScript](docs/installation.md#optional-native-tools) for discovery | `node:test` |
| [TypeScript](docs/javascript-replay.md#try-both-projects) | Empty options clear `?page=2` | Node.js 24 or 26 and locked TypeScript 5.9.3 | `node:test` on a clean build |
| [Command](docs/command-replay.md) | Shipping at 50 goes from `free` to `paid` | Command arguments, named inputs and any build tools | Evidence only |
| [Local HTTP](docs/http-replay.md) | Status stays 201, `discount` goes from `0` to `null` | A foreground service that accepts an inherited loopback socket | Evidence only |

<a id="run-on-demand"></a>
<a id="use-the-python-checkout-script-on-your-pr"></a>

## Review your branch

From your project root on a trusted branch, compare the latest commit (`head`) to the merge base shared with `main` (`base`). Both refs must be available locally.

```sh
undertow init --against main
```

Inspect `undertow.yml` and, for Python, `undertow_probe.py`. Replace the samples with public inputs your callers use. If `init` finds no supported function, [supply a scenario](docs/installation.md#review-your-branch). Command and HTTP reviews always need one.

```sh
undertow doctor --against main
undertow review --against main --output .undertow/branch
```

Read both outcomes and [coverage](docs/behavior-replay.md#coverage) in `.undertow/branch/summary.md`. Check how many planned inputs were compared. Unavailable cases leave the result unknown. Use a fresh output directory for each review.

For a Python, JavaScript or TypeScript finding, select `base`, `head` or `skip` at the prompt.

```sh
undertow export --against main --evidence .undertow/branch --expect ask
```

Inspect the verified test and run it with your own suite before adopting it. [Troubleshooting](docs/installation.md#troubleshooting) · [Python checkout script](docs/behavior-replay.md#probe-a-public-api-and-export-a-pytest-test) · [Manual GitHub Actions workflow](docs/examples/behavior-replay.yml)

<a id="which-behavior-should-the-test-keep"></a>
<a id="three-regressions-that-pass-the-existing-suite"></a>

## Run the examples

**What does the shopper see when the last unit is reserved?** In the synthetic stock-feed example, all four [existing tests](evaluation/replay-examples/stock-feed/source/existing_tests.py) pass on both commits. The listing test supplies its own numeric response. A [probe](evaluation/replay-examples/stock-feed/probe.py) connects the real feed to the listing.

| Two units in stock, both reserved | Base | Head |
| --- | --- | --- |
| API response | `{"available": 0}` | `{"available": false}` |
| Listing | **Sold out** | **Check availability** |
| [Exported test](evaluation/replay-examples/results/stock-feed/regression.py) keeping the numeric response | Pass | Fail |

Back in the Undertow source root with the quickstart environment active, run the existing tests and the exported assertion on both commits.

```sh
examples=$(mktemp -d)
python3 evaluation/replay-examples/run.py --case stock-feed --output "$examples/stock"
```

To run [all five examples](evaluation/replay-examples/README.md), omit `--case stock-feed`, use a fresh output directory and install IANA time-zone data for the ferry case. The [verification results](evaluation/replay-examples/results/verification.json) include both kinds of decision.

- **Keep base** when a refactor mistakes a second refund for a retry. The [customer receives half the money](evaluation/replay-examples/results/refunds/report.json), `$40` instead of `$80`.
- **Keep head** when a fix [distributes the last cent](evaluation/replay-examples/results/credit-split/regression.py) of a $10 credit split three ways.

<a id="historical-benchmark-for-complementary-behavioral-coverage"></a>
<a id="historical-benchmark"></a>

## How often did replay add something?

Across [21 historical Click and HTTPX comparisons](evaluation/benchmark.md#what-the-probes-added), automatic discovery found **zero eligible targets**. Four reusable probes reproduced differences in **five comparisons**. Only the HTTPX refactor above revealed a material effect missing from the PR description and tests. The other four confirmed behavior already described or tested.

A separate [Click replay](evaluation/click-replay.md) used a probe written from a known issue. The command printed its input, then unexpectedly printed `Aborted!` and exited with status 1. On that revision 738 existing tests passed. The exported test passed before the bug, failed with it and passed again after the fix. [Manual Click demo](https://github.com/alpercandemir/undertow-showcase/actions/workflows/behavior-replay.yml)

Undertow is for trusted, on-demand reviews. The [roadmap](docs/roadmap.md#readiness-decision) keeps v1.0 on hold. Whether writing probes pays off in live reviews remains an open question. [External maintainer pilot](evaluation/maintainer-replay-pilot.md) · [Undertow’s own pilot](evaluation/pytest-export-pilot.md) · [Architecture walkthrough](docs/architecture.md)
