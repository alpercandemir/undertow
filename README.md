<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

**See what changed before you decide what to assert.**

Undertow is an experimental differential testing tool for Git. It runs the same inputs on two commits and compares what callers observe. Choose an outcome and Undertow can turn it into a verified test.

[Try the local demo](docs/installation.md#first-review) · [Review a pull request](#review-a-pull-request) · [Architecture](docs/architecture.md) · [Evaluation](evaluation/README.md)

## What can Undertow find on its own?

In this [GitHub Actions demo](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494590612#summary-152369310890), a fee waiver changes from `amount >= 100` to `amount > 100`. Undertow reads the threshold from the Python function and generates three inputs.

| Call | Before | After |
| --- | --- | --- |
| `fee(99)` | 5 | 5 |
| **`fee(100)`** | **0** | **5** |
| `fee(101)` | 0 | 0 |

Only `fee(100)` changed. Undertow confirms the difference by repeating the calls on both commits and rerunning `fee(100)` alone. The reviewer decides whether 100 should qualify for the waiver.

<a id="what-changed-in-httpx"></a>

## When do you need a probe?

In our [retrospective run of HTTPX #3364](evaluation/benchmark.md#what-the-probes-added), 1,425 tests passed on each commit with external network tests excluded. Undertow's [automatic discovery](docs/pull-requests.md#automatic-cases) skipped the `Request` class and **ran zero cases**.

We wrote a [probe](evaluation/probes/httpx_query_params.py) to build a request and return its URL. We supplied `params={}` without specifying an expected result.

```python
def probe(params):
    request = httpx.Request("GET", "https://example.invalid/?a=1", params=params)
    return str(request.url)
```

```diff
- https://example.invalid/?a=1
+ https://example.invalid/
```

The empty dictionary now clears the query. HTTPX [added its own test](https://github.com/encode/httpx/pull/3440) for that behavior after the refactor. We chose the new URL and [verified](evaluation/results/httpx-query-params/verification.json) that the [generated test](evaluation/results/httpx-query-params/test_undertow_regression.py) passed on the new commit and failed on the old one.

[Reproduce the HTTPX comparison](docs/behavior-replay.md#replay-an-httpx-query-change)

<a id="historical-benchmark"></a>

> In an [earlier benchmark](evaluation/benchmark.md#what-we-measured) across 21 Click and HTTPX comparisons, automatic discovery found no eligible functions. Four reusable probes reproduced **6 of 18** behavior changes known in advance.

## Review a pull request

**Trusted internal branches only.** The GitHub Actions preview executes code from both commits. Read the [security requirements](SECURITY.md) first.

1. Copy the [pinned workflow](docs/examples/undertow-pr.yml) to `.github/workflows/undertow.yml` on the default branch. You can [add your own cases](docs/pull-requests.md#add-business-cases).
2. Open a PR and [check how many cases ran](docs/pull-requests.md#read-the-check). A confirmed difference can pass the check. An unavailable comparison fails it. Zero attempts mean unknown coverage.
3. A repository writer can [choose one finding](docs/pull-requests.md#select-one-finding) and keep the original (`base`) or changed (`head`) behavior in a test. Automatic review and `skip` leave the branch unchanged.

Undertow adds a test to the PR branch only after [verifying it on both commits](docs/architecture.md#isolated-verification). The test must pass on the chosen commit and fail at the generated assertion with the recorded result on the other.

## Supported projects

| Scenario | What it compares | Verified test |
| --- | --- | --- |
| [Python](docs/behavior-replay.md) | Return values and exception class names | pytest |
| [JavaScript and TypeScript](docs/javascript-replay.md) | Function results, throws and rejections | `node:test` |
| [Commands](docs/command-replay.md) | Exit status, stdout and stderr | Report only |
| [Local HTTP](docs/http-replay.md) | Status codes and selected response fields | Report only |

[Automatic inputs](docs/pull-requests.md#automatic-cases) cover selected single-argument Python functions and named JavaScript or TypeScript exports. Commands and HTTP require explicit scenarios.

[Setup](docs/pull-requests.md#set-up-once) · [Dependencies](docs/pull-requests.md#project-dependencies) · [Test layouts](docs/pull-requests.md#choose-a-test) · [Workflow migration](docs/actions-migration.md)

[Five runnable examples](evaluation/replay-examples/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Glossary](GLOSSARY.md)
