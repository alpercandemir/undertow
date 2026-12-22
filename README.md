<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="112">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <b>Your tests pass. But what did your change really change?</b>
</p>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://github.com/alpercandemir/undertow/releases/latest"><img src="https://img.shields.io/github/v/release/alpercandemir/undertow" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/status-hobby%20experiment-257de0" alt="Status: hobby experiment">
</p>

<p align="center">
  <img src="docs/assets/readme-hero.svg" width="100%" alt="A terminal. A change from >= 50 to > 50 passes both tests. undertow try then shows that order_total([20, 30]) changed from 50 to 55.">
</p>

> **This is a hobby project, built to test one idea: your tests already see more than they check.**
> We built the tool, then measured where the idea holds and where it breaks. The answer is mixed, and it is all below.

## The idea

A test calls your code, receives a result and checks a part of it. Nobody looks at the rest.

Undertow does. It runs your existing Python tests on the code before and after your change and compares every result they receive. You configure nothing, write no new tests, and no AI model is involved.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-how-it-works-dark.svg">
  <img src="docs/assets/readme-how-it-works-light.svg" width="100%" alt="Your tests run on the old and the new code. Undertow compares every result, then repeats the run and leaves out what varies by itself.">
</picture>

This happens in real projects too. [HTTPX #2998](https://github.com/encode/httpx/pull/2998) changed what `iter_text()` yields. One test received the different result and still passed. That change was a deliberate fix, so Undertow never says "bug". It shows what changed, and you decide whether you meant it.

## Does it work?

### 400 planted bugs

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-injected-bugs-dark.svg">
  <img src="docs/assets/readme-injected-bugs-light.svg" width="100%" alt="Bugs that Undertow showed. The tests run the code but check nothing: 117 of 170. Careful tests let the bug through: 7 of 47. No test runs the code: 0 of 48. The tests already fail: 261 of 285.">
</picture>

**Undertow can stand in for a missing check. It cannot stand in for a missing input.** Careful tests check almost everything they receive, so a bug that gets past them usually needs an input that no test uses.

We put 400 small bugs into Click, sqlparse, boltons and structlog, one at a time. The first group is the same bugs again, after a script removed the checks from the tests. The chart leaves out 20 bugs that change nothing a caller can see. [How we measured](evaluation/injected-bugs.md)

### 48 real pull requests

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-pull-requests-dark.svg">
  <img src="docs/assets/readme-pull-requests-light.svg" width="100%" alt="Known changes that Undertow showed. First four projects: 8 of 20, with a false alarm on 0 of 8 pull requests that change nothing. Four more projects: 10 of 19, with a false alarm on 3 of 8.">
</picture>

**It depends on the project.** Undertow does well when tests call functions that return values, as in marshmallow and tomlkit. It showed nothing in Requests, where three of four changes sit behind a local test server. It also showed nothing in Rich, where some results go to a stream and a bug in Undertow, now fixed, hid others.

We wrote down what each pull request changes before the first run and have not edited those lists since. Later fixes do not count here, because a fix cannot be judged by the case that inspired it. Every hit and miss is in the [first](evaluation/heldout.md) and [second](evaluation/heldout-2.md) evaluation.

> **Read these numbers with care.** An AI assistant that also works on Undertow chose the projects, wrote the lists and scored the results. No maintainer of these projects has checked them.

## Try it

You need Git, and a project that runs its tests with pytest on Python 3.12 or later, on Linux or macOS. Undertow runs your code with your permissions, so [use it on code you trust](SECURITY.md#local-trial).

```sh
uv tool install git+https://github.com/alpercandemir/undertow@v0.10.0
cd your-project
undertow try
```

Run it before you commit. It includes uncommitted work and uses your project's `.venv`. Your tests run at least twice, so a comparison with 0.10.0 took between 10 seconds and 4 minutes in our evaluations. [Install without uv, options and output](docs/installation.md)

**Keep a result as a test.** Findings are numbered. `undertow keep old 1` saves the old result of finding 1 as a normal pytest test, but only after the test passes on the old code and fails on the new. It works for functions called with plain values, not for methods. [Details](docs/installation.md#keep-a-result-as-a-test)

**Run it on every pull request.** Copy [one workflow file](docs/examples/undertow-try.yml). It can only read your repository, needs no secrets and writes to the job summary. A difference never fails the check. [Guide](docs/pull-requests.md)

## What it cannot see

- **Calls that no test makes.** It names changed functions that no test reached. For some simple functions it also tries [inputs close to the tested ones](docs/architecture.md#inputs-close-to-observed-calls).
- **Effects that are not results.** Text written to a stream or file, timing, log output and exception messages are not compared.
- **Results that vary.** Random values and dates differ on every run, so they are left out. In 0.10.0 this includes calls to a local server on a random port. Values that come back in a different order each time can still look like a change in 0.10.0.
- **Calls whose input changed.** If a model gets a new field, the old and the new call no longer match. Undertow lists them and shows both results, but you have to judge them. 0.10.0 skips them without a word.
- **Changes behind a broken test.** Tests that fail on both versions are listed. A long list usually means that a dependency is missing.

For calls that no test makes, you can [write the inputs yourself](docs/installation.md#first-review). That also works for [JavaScript and TypeScript](docs/javascript-replay.md), [commands](docs/command-replay.md) and [local HTTP services](docs/http-replay.md).

## Similar projects

Others explore the same question. [BeTell](https://github.com/smythi93/BeTell) also compares a Python project's own tests on both versions. [RunBoth](https://github.com/runboth/runboth) generates inputs instead of using tests. [RealDiff](https://github.com/issacnitin/RealDiff) compares test runs in .NET.

## Learn more

[Local guide](docs/installation.md) · [Pull requests](docs/pull-requests.md) · [How it works](docs/architecture.md#observed-calls) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Glossary](GLOSSARY.md)
