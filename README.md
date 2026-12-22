<p align="center">
  <img src="docs/assets/undertow-logo.png" alt="Undertow logo" width="96">
</p>

<h1 align="center">Undertow</h1>

<p align="center">
  <a href="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml"><img src="https://github.com/alpercandemir/undertow/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://github.com/alpercandemir/undertow/releases/latest"><img src="https://img.shields.io/github/v/release/alpercandemir/undertow" alt="Latest release"></a>
</p>

**See what your change really changed, even when the tests still pass.**

```sh
undertow try
```

Undertow runs your existing Python tests on the code before and after your change. It compares every result that the tests receive and shows the ones that differ. You configure nothing and name nothing.

```text
Changed, and your tests still pass

  1  httpx._models.Response.iter_text()
     before  yields 'Hello, world!', ''
     after   yields 'Hello, world!'
     seen in tests/models/test_responses.py::test_iter_text
```

This is a real change, [HTTPX #2998](https://github.com/encode/httpx/pull/2998). A test received the different result and still passed. Here the change was a deliberate fix. Undertow shows what changed, and you decide whether you meant it.

## Install

You need Git, and a project that runs its tests with pytest on Python 3.12 or later, on Linux or macOS.

```sh
uv tool install git+https://github.com/alpercandemir/undertow@v0.11.0
cd your-project
undertow try
```

Run it before you commit. It includes uncommitted work and uses your project's `.venv`. On a branch, it compares with the point where you left the main branch. It runs your code with your permissions, so [use it on code you trust](SECURITY.md#local-trial). [Install without uv, options and output](docs/installation.md)

## Use it on every pull request

Copy [this workflow](docs/examples/undertow-try.yml) to `.github/workflows/undertow.yml`. The next pull request shows its changes in the job summary.

- **No configuration, no secrets, no comments.** It can only read your repository, so it also works for forks.
- **A difference never fails the check.** You decide what you meant.
- **No comparison, no green check.** If Undertow could not compare, the check fails and says why. Tests that could not run are listed.

[Guide and limits](docs/pull-requests.md)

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

Undertow saves the test only after it passes on the side you chose and fails on the other. It works for functions called with plain values, not for methods. [Details](docs/installation.md#keep-a-result-as-a-test)

## How well does it work?

**On projects it had never seen, `undertow try` showed 8 of 20 known behavior changes in one evaluation and 10 of 19 in a second.** Each time we picked 24 merged pull requests from four well-known projects and wrote down the expected changes before the first run. We have not edited those lists since.

**It can also report something that did not change.** Each evaluation has 8 pull requests that change no behavior. In the first, Undertow reported nothing on them. In the second, it reported something on 3. Two of those come from a project that returns some values in an order that changes by itself. This release [fixes that](evaluation/heldout-2.md#what-we-fixed-afterwards). Of all 20 pull requests without a behavior change that we have tried, one still gets a report, and an edited test causes it.

| Project | Shown | What decided it |
| --- | ---: | --- |
| marshmallow | 5 of 5 | Its tests call functions that return values. |
| packaging | 3 of 6 | Some new results were generators, whose values Undertow did not show. |
| Requests | 0 of 4 | Three go through a local server whose address changes on every run. No test makes the fourth call. |
| Rich | 0 of 5 | Two results go to a stream, two were lost to a bug in Undertow, and one replaces a method of Python itself. |
| tomlkit | 4 of 4 | Every change came with a test that makes the call. |
| jsonschema | 3 of 6 | Two changes have no test that ran on both versions. One is not visible in the text of an error. |
| astroid | 2 of 4 | The text of an object hides one new value. One change is not a result. |
| arrow | 1 of 5 | Three changes have no test. One adds an argument that the old version rejects. |

This release [shows 14 of 20](evaluation/heldout-2.md#the-earlier-pull-requests) on the first list, because it handles generators and local servers and no longer has that bug. We still quote 8, because a fix cannot be judged by the case that inspired it. The second list stays at 10 of 19.

A comparison took between 11 seconds and 4 minutes, because your tests run at least twice. Every hit, miss and limit of the [first](evaluation/heldout.md) and [second](evaluation/heldout-2.md) evaluation.

On Click and HTTPX, the projects we used to improve the command, it showed [14 of 18](evaluation/try.md). Expect a result closer to the first two numbers.

We put 400 small bugs into four projects: when tests ran the code but checked nothing, `undertow try` showed 117 of the 170 bugs they let through, but when a project's own careful tests missed a bug, it showed only 7 of 47. [How we measured](evaluation/injected-bugs.md)

## What can it miss?

- **Calls that no test makes.** Undertow sees what your tests see. It names changed functions that no test reached, and for some simple functions it also tries [inputs close to the tested ones](docs/architecture.md#inputs-close-to-observed-calls).
- **Effects that are not results.** It compares returned and yielded values and exception types. Text written to a stream or file, timing, log output and exception messages are not compared.
- **Results that vary.** Random values and dates differ on every run, so they are counted and left out. If a test calls the same function from several threads, their order can vary and [look like a change](evaluation/injected-bugs.md#false-report).
- **Calls whose input changed.** If your change adds a field to a model, the old and the new input are no longer equal. Undertow then skips the calls that receive it and does not tell you.
- **Whatever a broken test would have shown.** Undertow lists the tests that fail on both versions. A long list usually means that a dependency is missing.

If no test makes the call you care about, you can [write the inputs yourself](docs/installation.md#first-review). That also works for [JavaScript and TypeScript](docs/javascript-replay.md), [commands](docs/command-replay.md) and [local HTTP services](docs/http-replay.md).

## Learn more

[Local guide](docs/installation.md) · [Pull requests](docs/pull-requests.md) · [How it works](docs/architecture.md#observed-calls) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Glossary](GLOSSARY.md)
