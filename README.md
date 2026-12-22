<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

**See what your change really changed, even when the tests still pass.**

```sh
undertow try
```

That is the whole command. There is no configuration to write and no function to name. Undertow runs your existing Python tests before and after your change, watches every result your code hands back, and shows the ones that differ.

```text
Changed, and your tests still pass

  1  httpx._models.Response.iter_text()
     before  yields 'Hello, world!', ''
     after   yields 'Hello, world!'
     seen in tests/models/test_responses.py::test_iter_text
```

This comes from [HTTPX #2998](https://github.com/encode/httpx/pull/2998). An existing test received the different result and still passed. Here the change was a deliberate fix. Undertow shows what changed, and you decide whether you meant it.

[Install](#install) · [Review a pull request](#review-a-pull-request) · [How it works](docs/architecture.md#observed-calls) · [Evaluation](evaluation/try.md)

## Why use it?

A passing test suite tells you that your assertions hold. It does not tell you what else moved. That gap matters most when you did not write the code yourself.

- **Nothing to set up.** Your tests already call your code with realistic values.
- **A change cannot hide itself.** The old commit's tests check the new code, even if the change edits or deletes them.
- **Gaps are visible.** Undertow names changed functions that no test reached.
- **Results are real.** Every difference was produced by both commits and then produced again. No model is involved.

On [20 past Click and HTTPX pull requests](evaluation/try.md), it showed **14 of 18** known behavior changes and reported nothing on the four controls. We tuned it on the same pull requests, so expect less elsewhere. It sees the calls your tests make. For changed functions that only compute a value, it also tries [inputs close to those calls](docs/architecture.md#inputs-close-to-observed-calls).

## Install

You need Git, pytest and Python 3.12 or later on Linux or macOS. Undertow uses your project's `.venv` when there is one.

```sh
uv tool install git+https://github.com/alpercandemir/undertow.git
cd your-project
undertow try
```

Run it before you commit. Uncommitted work is included, new files too. On a branch, it compares with the point where you left the main branch. It runs the tests of both versions with your permissions, so [use it on code you trust](SECURITY.md#local-trial). [Options and output](docs/installation.md#compare-through-your-own-tests)

## Keep a result as a test

Findings are numbered. Choose `old` or `new`, and the next change inherits the check.

```sh
undertow keep old 1
```

```python
from shop import fee


def test_fee_kept():
    assert fee(100) == 0
```

Undertow saves the test only after it passes on the commit you chose and fails on the other one with the recorded result. It never overwrites a file. This works for top-level functions called with plain values. Methods and calls that need an object are refused, so the HTTPX finding above cannot be kept this way. [Details](docs/installation.md#keep-a-result-as-a-test)

<a id="what-changed-in-httpx"></a>

## When do you need a probe?

When no test makes the call you care about. [HTTPX #3364](https://github.com/encode/httpx/pull/3364) is an example. 1,425 tests passed on both commits, with external network tests left out, and none of them made a request with `params={}`. We wrote a [probe](evaluation/probes/httpx_query_params.py) that does, without saying what the result should be.

```python
def probe(params):
    request = httpx.Request("GET", "https://example.invalid/?a=1", params=params)
    return str(request.url)
```

```diff
- https://example.invalid/?a=1
+ https://example.invalid/
```

The empty dictionary now clears the query. HTTPX later [added its own test](https://github.com/encode/httpx/pull/3440) for that behavior. [Reproduce it](docs/behavior-replay.md#replay-an-httpx-query-change) or [write your own probe](docs/installation.md#write-a-scenario-by-hand).

## Review a pull request

**Trusted internal branches only.** The GitHub Actions preview executes code from both commits. Read the [security requirements](SECURITY.md) first.

1. Copy the [pinned workflow](docs/examples/undertow-pr.yml) to `.github/workflows/undertow.yml` on the default branch. You can [add your own cases](docs/pull-requests.md#add-business-cases).
2. Open a PR and [check how many cases ran](docs/pull-requests.md#read-the-check). A confirmed difference can pass the check. An unavailable comparison fails it. Zero attempts mean unknown coverage.
3. To keep a result as a test, use [`undertow keep`](docs/installation.md#keep-a-result-as-a-test) locally. The review never changes your branch.

## Supported projects

| Scenario | What it compares | Verified test |
| --- | --- | --- |
| [Python](docs/behavior-replay.md) | Return values and exception class names | pytest |
| [JavaScript and TypeScript](docs/javascript-replay.md) | Function results, throws and rejections | `node:test` |
| [Commands](docs/command-replay.md) | Exit status, stdout and stderr | Report only |
| [Local HTTP](docs/http-replay.md) | Status codes and selected response fields | Report only |

[Local guide](docs/installation.md) · [GitHub Actions guide](docs/pull-requests.md) · [Architecture](docs/architecture.md) · [Five runnable examples](evaluation/replay-examples/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Glossary](GLOSSARY.md)
