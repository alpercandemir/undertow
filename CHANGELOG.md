# Changelog

## Unreleased

### Fixed

- `undertow try` no longer mixes up calls that a test makes from several threads. It matched them by one common order, but which thread runs first can differ. A client and a server that call the same function could therefore look like a change, or fill the list of calls that were not fully compared. [How it works](docs/architecture.md#observed-calls)

## 0.11.0 · 2026-12-22

`undertow try` compares more calls, tells you which ones it could not compare, runs on more projects and reports fewer differences that are not real. The commands and the workflow work as before.

### Added

- `undertow try` lists every call that it could not fully compare, with the reason. Before, it skipped such calls and could still say "No difference". Adding a field to a model was enough to hide a changed result. The report lists them under `not_compared`. If no call could be fully compared, the command fails and says why. [How it works](docs/architecture.md#observed-calls)
- A function that moved to another file is now compared.
- Calls that contain the port of a local test server are now compared. The system picks a new port on every run, so these calls never matched. Reports show such a port as `<port>`. A port that your project chooses itself is still compared. [How it works](docs/architecture.md#observed-calls)
- A returned generator shows the values that the caller reads. Before, it showed `<generator object>`, so moving a `yield` into a helper looked like a change and could hide a real one. [How it works](docs/architecture.md#observed-calls)
- `undertow try` and `undertow keep` work on projects whose build writes a version file that Git ignores, such as urllib3 and humanize. Before, neither version could be imported. Both versions now get the same copy from your working tree. This covers files that `pyproject.toml` declares for hatch-vcs or setuptools-scm. If the file does not exist yet, the output says how to create it. [How it works](docs/architecture.md#generated-version-files)

### Fixed

- Long lists, long generators and deeply nested data are read much further. Lists used to end after 400 items and generators after 100 values, and any change after that counted as equal.
- `undertow try` no longer stops with a misleading message when a change affects thousands of tests.
- A result that holds the same items in another order is no longer reported when that order changes by itself. Python orders a set of objects by memory address, so such a difference could appear twice by chance. A stable change of order, such as a reversed sort, is still reported. [How it works](docs/architecture.md#observed-calls)
- Tests that limit their memory no longer break while they handle large `bytes` or `str` values. Undertow wrote such a value as text in full before it shortened it, which could take four times the memory of the value. In urllib3, 16 tests failed on both versions because of this, so changes behind them stayed hidden. [How it works](docs/architecture.md#observed-calls)
- When pytest stops before it collects a test, for example because `conftest.py` cannot be imported, the output gives the reason. Before, it only said that no test ran.
- `undertow try` spends less time watching code outside your project.

### Evaluation

- A [second independent evaluation](evaluation/heldout-2.md) on 24 new pull requests from tomlkit, astroid, jsonschema and arrow. `undertow try` showed 10 of 19 changes, the same as 0.10.0. It also reported something on 3 of 8 pull requests that change no behavior. Two of them come from an order that changes by itself, which this release fixes.
- A [test with 400 injected bugs](evaluation/injected-bugs.md) in four projects. When tests ran the code but checked nothing, `undertow try` showed 117 of the 170 bugs they let through. When a project's own careful tests let a bug through, it showed 7 of 47.

### Known gaps

- A call with a changed input is listed with both results, but it is not a numbered finding, so you have to judge it yourself and `undertow keep` cannot save it.
- If a test calls the same function from several threads, their order can vary and look like a change. [Example](evaluation/injected-bugs.md#false-report)

## 0.10.0 · 2026-12-22

The first release since 0.5.0. Versions 0.6 to 0.9 were never published. Undertow now starts with one command, `undertow try`, that needs no input.

### Pull requests

- [One short workflow](docs/pull-requests.md) runs `undertow try` on every pull request and writes the result to the job summary. It only reads the repository, uses no secrets and works for forks. A difference passes the check. A comparison that could not run fails it and says why.
- It replaces automatic discovery as our recommendation for Python, which showed none of 18 known changes. [Why](docs/architecture.md#pull-requests)

### Evaluation

- An [independent evaluation](evaluation/heldout.md) on 24 pull requests from four other projects. `undertow try` showed 8 of 20 changes that were written down before the first run, and reported nothing on 8 pull requests without a behavior change. It also exposed a bug that this release [fixes](evaluation/heldout.md#what-we-fixed-afterwards). The earlier 14 of 18 comes from projects we used to improve the command.

### Zero-input comparison

- `undertow try` runs your existing Python tests before and after your change and shows every result that differs, including those your tests do not notice. It includes uncommitted work and new files without changing your files, index, stash or branches. It needs no configuration, probe or function name. [How it works](docs/architecture.md#observed-calls)
- `undertow keep old 1` or `undertow keep new 1` saves one side of a finding as a normal pytest test, such as `assert fee(100) == 0`. The test must first pass on that commit and fail on the other with the recorded result. Methods and calls that need objects are refused. [Details](docs/installation.md#keep-a-result-as-a-test)
- `undertow try` also finds some changes at values your tests never use, such as `>=` becoming `>`. It tries inputs close to the recorded ones, only in changed functions that a static check shows have no side effects. Methods and functions that use imports are skipped. [How it stays safe](docs/architecture.md#inputs-close-to-observed-calls)
- Saved reports mark uncommitted work with `head.uncommitted`. A project without pytest gets one sentence that explains the fix.
- `undertow try` also names changed functions that no test reached, existing tests that stopped passing, and tests that fail on both versions, for example because a dependency is missing. It requires Python 3.12 or later and pytest in the project's environment.

### Scenario review in GitHub Actions

- [One caller](docs/scenario-review.md) handles automatic reviews on trusted internal branches. It discovers supported Python, JavaScript and TypeScript changes and combines them with reviewed cases.
- Each commit uses its own supported dependencies. The summary reports setup failures, skipped targets and incomplete comparisons.
- A separate publisher updates one advisory comment. Automatic review produces evidence only.

### Removed

- The manual job that committed one test to a PR branch. Callers that pin an earlier commit keep it. Use `undertow keep` or `undertow export` to save a test locally. [Why](docs/architecture.md#what-we-removed)
- The v0.5 source review Action, the replay comment Action and earlier evaluation evidence. The tag `evaluation-archive-2026-12-22` keeps all of them.

### Upgrading

For a Python project with tests, delete the old caller and copy the [new workflow](docs/pull-requests.md). To keep the scenario review, replace the whole caller. The new one has a single pin and no manual job, so it no longer needs `contents: write`. [Steps](docs/actions-migration.md)

Earlier versions are described under [published releases](https://github.com/alpercandemir/undertow/releases).
