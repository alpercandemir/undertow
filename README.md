<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

**Your tests passed. What changed for callers?** Undertow runs the same inputs on two Git commits and shows where the results differ. You decide which behavior to keep and can turn it into a regression test. No model or API key is required.

[Run locally](#install-the-cli) · [Add a PR check](#github-actions) · [Supported projects](#choose-a-workflow)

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

**An empty dictionary now clears the query.** We chose to keep that change. Undertow [generated a pytest test](evaluation/results/httpx-query-params/test_undertow_regression.py) and [verified it on both commits](evaluation/results/httpx-query-params/verification.json). It passed after the refactor and failed at the expected assertion before it. [Reproduce this review](docs/examples/httpx.md#try-it-locally)

## How it works

1. **Choose a scenario.** Describe what to call and which inputs matter. Undertow can suggest inputs for some changed functions. You can edit them or write your own.
2. **Compare the commits.** Undertow runs each batch twice by default in fresh copies. It reports a difference only if the results are stable and the difference repeats with that input alone.
3. **Decide what to keep.** Request a fix, accept the change or investigate further. You can save a verified test for Python, JavaScript or TypeScript.

| Where to run | When | What you get |
| --- | --- | --- |
| [Local CLI](#install-the-cli) | On demand from your project | Report and optional verified test |
| [Automatic PR check](#github-actions) | On trusted branches in the same GitHub repository | The CLI report in Actions and an artifact for local export |
| [Manual Python Action](docs/behavior-replay.md#dispatch-from-github-actions) | A maintainer chooses two commits after CI | Job summary and report files |

## Install the CLI

You need Linux or macOS, Git, `cp` and a current Python 3.11+ with venv and pip. Run this from any directory.

```sh
python3 -m venv "$HOME/.venvs/undertow"
. "$HOME/.venvs/undertow/bin/activate"
revision=69ebbc312a46852b6c3b75e63c8840181cd994dc
python -m pip install "undertow[pytest] @ git+https://github.com/alpercandemir/undertow.git@$revision"
undertow --version
```

Expect `undertow 0.10.0`. In a new shell, repeat the activation line. [Installation help](docs/installation.md)

**Replay runs both commits with your permissions.** Use trusted code and public inputs in a [disposable environment without credentials](SECURITY.md).

<a id="first-review"></a>
<a id="run-the-examples"></a>

<details>
<summary><strong>Try a self-contained Python demo</strong></summary>

Create two commits that return different values for an empty stock count.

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

Without `--against`, Undertow compares the latest commit with its first parent. Inspect the suggested inputs before running them. The generated files are uncommitted, so a working tree warning is expected.

```sh
undertow init
cat undertow.yml undertow_probe.py
undertow doctor
undertow review --max-findings 2 --output .undertow/stock
```

Five of six inputs match. Only zero changes.

```text
Input: probe(0)
base: {"returned": 0}
head: {"returned": false}
```

The shop promises a number, so keep the original behavior (`base`).

```sh
undertow export --evidence .undertow/stock --expect base --output .undertow/keep
```

Expect `base pass · head fail`. The verified test is in `.undertow/keep/test_undertow_regression.py`. See [how the type change affects a shopper](docs/architecture.md#a-change-the-existing-tests-missed).

</details>

<a id="run-on-demand"></a>
<a id="use-the-python-checkout-script-on-your-pr"></a>

## Review your branch

Start at your project's root on a feature branch. Commit your changes and install the dependencies for both revisions. With `--against main`, Undertow compares the branch point shared with `main` (**base**) to your committed `HEAD` (**head**). Use `origin/main` if needed.

### Set up once

For a changed Python, JavaScript or TypeScript function, ask for a starting scenario. JS/TS needs [Node.js setup](docs/installation.md#optional-native-tools).

```sh
undertow init --against main
```

Review the scenario in `undertow.yml`. For Python, inspect `undertow_probe.py` to see which function it calls and with what inputs. Replace samples with cases your users care about. If discovery finds nothing, [write a scenario by hand](docs/installation.md#write-a-scenario-by-hand). Commands and HTTP services always use hand-written configuration.

### Run after your tests pass

```sh
undertow doctor --against main
undertow review --against main
```

`doctor` checks the setup without running your project. Commit the reviewed configuration and probe for teammates. Ignore `.undertow/` in Git. **On later branches, run just `undertow review --against main`** after your tests pass.

## Read the result

Open `summary.md` in the directory printed by `review`. Check how many **planned** cases were comparable. Python stops at the first confirmed difference by default. Use `--max-findings 2` to look for a second.

| Report | What to do |
| --- | --- |
| Difference observed | Check both outcomes against the intended behavior. A change can be intentional. |
| No difference observed | The compared inputs matched. Check [coverage](docs/behavior-replay.md#coverage) for gaps. |
| Comparison unavailable | Read the case reasons and [check your setup](docs/installation.md#troubleshooting). |

<a id="which-behavior-should-the-test-keep"></a>

### Keep a regression test

Run the `undertow export` command printed by `review`. Choose `base` to preserve the original behavior, `head` to keep the change, or `skip` to keep only the report. Undertow saves a verified test only after the chosen commit passes and the other fails at the intended assertion with the recorded result. Inspect the test and run it with your suite before committing it.

## GitHub Actions

**See it in a PR.** In [Showcase PR #9](https://github.com/alpercandemir/undertow-showcase/pull/9), a one-line change passed both payment tests at `99` and `101`. The [Actions summary](https://github.com/alpercandemir/undertow-showcase/actions/runs/49479365949#summary-152318783359) shows all six cases Undertow compared. Only the fee at exactly `100` changed, from `0` to `5`.

**Automatic PR review.** Use the [setup guide](docs/pull-requests.md) for repositories where you trust the code on every internal branch. The example runs the same CLI as local review.

1. Put the reviewed `undertow.yml` and any probe on the target branch first.
2. Copy [undertow-pr.yml](docs/examples/undertow-pr.yml) to `.github/workflows/undertow-pr.yml` in your project. Add the dependencies for both commits.
3. Open or update a same-repository PR. Read the Actions summary and download the three report files for [local test export](docs/pull-requests.md#export-a-test-locally).

The example skips forks and runs alongside CI. A difference keeps the check green. An unavailable review fails the check. Keep it optional while evaluating it. It posts no PR comments.

**Manual Python review.** Prefer to choose individual PRs after CI passes? Use the [manual workflow](docs/behavior-replay.md#dispatch-from-github-actions) with two commit IDs and a reviewed probe. That Action produces a different artifact and requires a fresh CLI review for verified export.

## Choose a workflow

| Guide | What it compares | Export |
| --- | --- | --- |
| [Python](docs/behavior-replay.md) | Return values and exception class names | pytest |
| [JS / TS](docs/javascript-replay.md) | Function results, throws and rejections | `node:test` |
| [Commands](docs/command-replay.md#configure-one-scenario) | Exit status, stdout and stderr | Report only |
| [Local HTTP](docs/http-replay.md#configure-undertowyml) | Status codes and selected response fields | Report only |

<a id="three-regressions-that-pass-the-existing-suite"></a>
<a id="historical-benchmark-for-complementary-behavioral-coverage"></a>
<a id="historical-benchmark"></a>

[More examples](evaluation/replay-examples/README.md) · [Engineering teams](docs/engineering-teams.md) · [Architecture](docs/architecture.md) · [Benchmarks](evaluation/benchmark.md) · [Roadmap](docs/roadmap.md)
