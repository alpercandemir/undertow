<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

Undertow shows what changed for callers even when the tests pass. It replays the same inputs on two Git commits and confirms each difference in isolation. You decide which behavior to keep.

In an [HTTPX refactor](#what-changed-in-httpx), 1,425 tests passed on both commits. Passing `params={}` started clearing the URL’s query string.

[Install the CLI](#install-the-cli) · [Review your branch](#review-your-branch) · [Try a demo](#first-review) · [Choose a workflow](#choose-a-workflow)

## Install the CLI

Use Linux or macOS, Git, `cp` and a current Python 3.11+ with venv, pip and [`tarfile.data_filter`](docs/installation.md#troubleshooting). Run these commands in any directory to install a pinned revision from GitHub.

```sh
python3 -m venv "$HOME/.venvs/undertow"
. "$HOME/.venvs/undertow/bin/activate"
revision=69ebbc312a46852b6c3b75e63c8840181cd994dc
python -m pip install "undertow[pytest] @ git+https://github.com/alpercandemir/undertow.git@$revision"
undertow --version
```

Expect `undertow 0.10.0`. The `[pytest]` extra enables Python test verification. In a new shell, repeat the second line to activate the environment.

[Installation guide](docs/installation.md) · [Local checkout](docs/installation.md#install-locally) · [Node.js and TypeScript setup](docs/installation.md#optional-native-tools) · [Troubleshooting](docs/installation.md#troubleshooting)

**Replay runs both commits with your permissions.** Use trusted code, reviewed settings and public inputs in a [disposable environment without credentials](SECURITY.md).

<a id="run-on-demand"></a>
<a id="use-the-python-checkout-script-on-your-pr"></a>

## Review your branch

Start at the root of your project on a feature branch. Commit the code you want to compare and install the dependencies needed by both revisions. The examples use a local `main` branch. Substitute `origin/main` if that’s the ref you have, or omit `--against main` throughout to compare the last commit with its first parent.

### Set up once

For a changed Python, JavaScript or TypeScript function, ask Undertow to suggest inputs. JavaScript and TypeScript discovery require the [locked compiler](docs/installation.md#optional-native-tools).

```sh
undertow init --against main
```

Inspect `undertow.yml` and, for Python, `undertow_probe.py`. Replace sample inputs with cases your callers care about. If there’s no suggestion, [write a small scenario](docs/installation.md#write-a-scenario-by-hand). For a command or local HTTP service, [start with a configuration](#choose-a-workflow) and skip `init`.

```sh
undertow doctor --against main
```

`doctor` checks the Git history, settings and tools without running your project. To share the setup, commit the reviewed configuration and probe. Add `.undertow/` to `.gitignore` to keep reports local.

### Run after your tests pass

```sh
undertow review --against main
```

Reuse this command on each branch. Undertow compares your committed `HEAD` (**head**) with the commit where your branch and `main` last shared history (**base**). It prints the path to a fresh directory under `.undertow/`.

Open `summary.md` there. Check both outcomes and [how many planned inputs were comparable](docs/behavior-replay.md#coverage). An unavailable case leaves the answer open. Python stops at the first confirmed difference by default. Add `--max-findings 2` to look for a second one.

### Keep a test if you want one

For a Python, JavaScript or TypeScript finding, copy the `undertow export` command printed by `review`. It points to that run’s evidence. Choose **base** to protect the old behavior, **head** to keep an intentional change or **skip** to keep only the report. Inspect the verified test and run it with your suite before adding it to the project.

For a repeatable example with explicit output paths, try the [first review](#first-review).

The [guide for engineering teams](docs/engineering-teams.md) walks through a PR from choosing inputs to reviewing a finding and keeping a regression test. If you [run replay manually in GitHub Actions](docs/behavior-replay.md#dispatch-from-github-actions), check the report even when the job passes. Findings exit successfully.

## Choose a workflow

| Workflow | What changes in the example | What you need | Verified export |
| --- | --- | --- | --- |
| [Python](docs/behavior-replay.md) | Stock count `0` → `false` | A supported typed function or a [probe](docs/installation.md#write-a-scenario-by-hand) | pytest via `[pytest]` |
| [JavaScript](docs/javascript-replay.md) | Empty options clear `?page=2` | Node.js 24 or 26, [locked TypeScript](docs/installation.md#optional-native-tools) for discovery | `node:test` |
| [TypeScript](docs/javascript-replay.md#try-both-projects) | Empty options clear `?page=2` | Node.js 24 or 26 and locked TypeScript 5.9.3 | `node:test` on a clean build |
| [Command](docs/command-replay.md) | Shipping at 50 goes from `free` to `paid` | [Command arguments and named inputs](docs/command-replay.md#configure-one-scenario), plus any build tools | Evidence only |
| [Local HTTP](docs/http-replay.md) | Status stays 201, `discount` goes from `0` to `null` | [Requests](docs/http-replay.md#configure-undertowyml) and a foreground service that accepts an inherited loopback socket | Evidence only |

<details>
<summary><strong>Example · Compare a command with just one YAML file</strong></summary>

Suppose customers run `python3 ./shipping.py 50` to get a shipping quote. Save this as `undertow.yml` in the project root. Replace the command and inputs with your own.

```yaml
version: 1
name: shipping
command: [python3, ./shipping.py, "{input}"]
cases:
  below: 49
  threshold: 50
  above: 51
```

Run `undertow doctor --against main`, then `undertow review --against main`. Undertow compares exit status, stdout and stderr. In the [shipping example](docs/command-replay.md#try-the-example), changing `>= 50` to `> 50` changes only the quote at 50.

</details>

## First review

After [installing the CLI](#install-the-cli), try this in any directory. It creates a temporary shop with two commits. In Python, `False == 0` is true. A JSON client can tell them apart. See [what that means for a shopper](#run-the-examples).

```sh
demo=$(mktemp -d)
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

Use a fresh [CLI environment](#install-the-cli) for this example. Install the HTTPX dependencies and check out the refactor. Its first parent is the version we want to compare.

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

</details>

<a id="which-behavior-should-the-test-keep"></a>
<a id="three-regressions-that-pass-the-existing-suite"></a>

## Run the examples

**What does the shopper see when the last unit is reserved?** In the synthetic stock-feed example, all four [existing tests](evaluation/replay-examples/stock-feed/source/existing_tests.py) pass on both commits. The listing test supplies its own numeric response. A [probe](evaluation/replay-examples/stock-feed/probe.py) connects the real feed to the listing.

| Two units in stock, both reserved | Base | Head |
| --- | --- | --- |
| API response | `{"available": 0}` | `{"available": false}` |
| Listing | **Sold out** | **Check availability** |
| [Exported test](evaluation/replay-examples/results/stock-feed/regression.py) keeping the numeric response | Pass | Fail |

These five examples use the [Undertow source checkout](docs/installation.md#install-locally). From its root with the pytest extra installed, run the stock example’s existing tests and exported assertion on both commits.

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
