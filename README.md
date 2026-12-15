<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

**Your tests passed. What changed for callers?** Undertow runs the same inputs on two commits in GitHub Actions. It shows differences that repeat, including when the input runs alone. You decide which behavior to keep.

[Set up the PR check](docs/pull-requests.md#set-up-once) · [See a payment PR](https://github.com/alpercandemir/undertow-showcase/pull/9) · [Supported projects](#supported-projects)

## GitHub Actions

**[Tested on GitHub](docs/plans/21-test-commit.md#hosted-acceptance).** Copy [one caller](docs/pull-requests.md#set-up-once) to `.github/workflows/undertow.yml`. Undertow discovers [supported changes](docs/pull-requests.md#automatic-cases) without a scenario. Add a [reviewed scenario](docs/engineering-teams.md#choose-the-cases-together) on the target branch for extra inputs. Open a trusted internal PR and read the [Actions summary](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494590612#summary-152369310890). Undertow [prepares dependencies](docs/pull-requests.md#project-dependencies) separately for each commit, compares the results and stops at the evidence. Supported projects need no dependency inputs or local installation.

**A repository writer can commit one test to the PR branch** by copying
a current finding reference into [Run workflow](docs/pull-requests.md#select-one-finding)
and choosing `base` or `head`. The default `skip` leaves the branch unchanged.
Keeping base can require an author fix. Check the project's own CI and any pending workflow approvals separately.

**Unpublished preview** · [GitHub walkthrough and release assessment](evaluation/release-validation-2026-12-15.md#github-walkthrough)

1. **Add one workflow.** Open a PR. Undertow prepares dependencies and finds supported changes automatically. Add scenarios for cases specific to your callers.
2. **Review the PR.** Read the check and a single updated comment when something needs attention. A difference can be intentional.
3. **Protect a decision.** Choose the original or changed behavior in GitHub Actions. For a supported layout, Undertow can add one verified test if the reviewed branch still matches. Leave the finding open and no test is generated.

The preview pins a full commit. An isolated job can update [one PR comment](docs/pull-requests.md#planned-pr-feedback). Release approval remains pending. [Current setup and limitations](docs/pull-requests.md) · [Security](SECURITY.md)

## What reviewers see

In this [historical payment PR](https://github.com/alpercandemir/undertow-showcase/pull/9), both existing tests passed. The [Actions summary](https://github.com/alpercandemir/undertow-showcase/actions/runs/49479365949#summary-152318783359) showed six comparable cases. Five matched. That run predates the decision form and test commit.

| Payment | Original fee | PR fee |
| --- | --- | --- |
| 99 | 5 | 5 |
| **100** | **0** | **5** |
| 101 | 0 | 0 |

If the waiver starts at 100, request a fix and keep the original behavior in a test. A reproducible difference can also be intentional, so the check stays green. An unavailable comparison fails the check. Always check how many planned cases ran.

<a id="what-changed-in-httpx"></a>

## What changed in HTTPX?

[HTTPX PR #3364](https://github.com/encode/httpx/pull/3364) refactored how requests handle query parameters. In our [retrospective run](evaluation/benchmark.md#what-the-probes-added), **1,425 tests passed on each commit** with external network tests excluded. Would a client still send `?a=1` if it passed an empty dictionary?

```python
httpx.Request("GET", "https://example.invalid/?a=1", params={})
```

Our [probe](evaluation/probes/httpx_query_params.py) builds the request and returns its URL without sending it. We varied one argument and left the expected result open.

| Caller passes | Before the PR | After the PR |
| --- | --- | --- |
| `params=None` | `/?a=1` | `/?a=1` |
| **`params={}`** | **`/?a=1`** | **`/`** |
| `params={"page": "2"}` | `/?a=1&page=2` | `/?page=2` |

**An empty dictionary now clears the query.** We chose to keep that change. Undertow [generated a pytest test](evaluation/results/httpx-query-params/test_undertow_regression.py) and [verified it on both commits](evaluation/results/httpx-query-params/verification.json). It passed after the refactor and failed at the expected assertion before it.

<a id="choose-a-workflow"></a>

## Supported projects

| Scenario | What it compares | Verified test |
| --- | --- | --- |
| [Python](docs/engineering-teams.md#choose-the-cases-together) | Return values and exception class names | pytest |
| [JS / TS](examples/javascript-replay/javascript/undertow.yml) | Function results, throws and rejections | `node:test` |
| [Commands](examples/command-replay/python/undertow.yml) | Exit status, stdout and stderr | Report only |
| [Local HTTP](examples/http-replay/undertow.yml) | Status codes and selected response fields | Report only |

<a id="three-regressions-that-pass-the-existing-suite"></a>
<a id="historical-benchmark-for-complementary-behavioral-coverage"></a>
<a id="historical-benchmark"></a>

[More examples](evaluation/replay-examples/README.md) · [Engineering teams](docs/engineering-teams.md) · [Architecture](docs/architecture.md) · [Benchmarks](evaluation/benchmark.md) · [Roadmap](docs/roadmap.md)

<a id="install-the-cli"></a>
<a id="first-review"></a>
<a id="run-the-examples"></a>
<a id="review-your-branch"></a>
<a id="run-on-demand"></a>
<a id="use-the-python-checkout-script-on-your-pr"></a>
<a id="which-behavior-should-the-test-keep"></a>

[Contributor reference](CONTRIBUTING.md) · [Reproduce earlier results](docs/installation.md#first-review)
