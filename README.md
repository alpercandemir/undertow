<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

**See what changed for callers, even when your tests pass.** The Undertow CLI runs the same inputs on two Git commits and confirms each difference in isolation. You decide which behavior to keep.

<a id="what-changed-in-httpx"></a>

In an [HTTPX refactor](docs/examples/httpx.md), 1,425 tests passed on both commits. Passing `params={}` started clearing the query string, turning `/?a=1` into `/`.

[Install](#install-the-cli) · [Review your branch](#review-your-branch) · [Workflows](#choose-a-workflow) · [Engineering teams](docs/engineering-teams.md)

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

Start at your project root on a feature branch. Commit your changes and install the dependencies for both versions. Undertow compares your latest commit (**head**) with the commit where your branch diverged from `main` (**base**). Substitute `origin/main` if needed.

### Set up once

Use `init` to suggest inputs for a changed Python, JavaScript or TypeScript function. JS/TS requires [Node.js setup](docs/installation.md#optional-native-tools). For commands and local HTTP services, [choose a configuration](#choose-a-workflow) and skip `init`.

```sh
undertow init --against main
```

Review `undertow.yml` and, for Python, `undertow_probe.py`. Replace sample inputs with cases your users care about. If nothing is suggested, [write a scenario by hand](docs/installation.md#write-a-scenario-by-hand).

### Run after your tests pass

```sh
undertow doctor --against main
undertow review --against main
```

`doctor` checks the setup without running your project. On later branches, reuse the configuration and run just the `review` command. Add `.undertow/` to `.gitignore` to keep reports local.

## Read the result

Open `summary.md` in the directory printed by `review`. Check [how many planned cases were comparable](docs/behavior-replay.md#coverage), even when the command succeeds.

- **Difference observed.** Inspect the input and both outcomes. The change may be intentional.
- **No difference observed.** The compared inputs matched. Check for skipped cases.
- **Comparison unavailable.** Read the case reasons and [troubleshoot the setup](docs/installation.md#troubleshooting).

Python stops at the first confirmed difference by default. Add `--max-findings 2` to `review` to look for another.

<a id="which-behavior-should-the-test-keep"></a>

### Keep a regression test

For a Python, JavaScript or TypeScript finding, run the `undertow export` command printed by `review`. Choose `base` to keep the original behavior, `head` to keep the change, or `skip` to keep only the report.

Undertow saves a verified test only when it passes on the chosen commit and fails at the intended assertion with the recorded result on the other. Run it with your own suite before adopting it.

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

[More examples](evaluation/replay-examples/README.md) · [GitHub Actions](docs/behavior-replay.md#dispatch-from-github-actions) · [Architecture](docs/architecture.md) · [Benchmarks](evaluation/benchmark.md) · [Roadmap](docs/roadmap.md)
