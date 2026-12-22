# Install and run Undertow locally

For pull requests, [set up GitHub Actions](pull-requests.md).

You need Linux or macOS, Git and Python 3.11 or later. `undertow try` needs Python 3.12 or later. Undertow runs code from both versions with your permissions, so [use it on code you trust](../SECURITY.md).

## Install for your project

With [uv](https://docs.astral.sh/uv/), run this from any directory.

```sh
uv tool install git+https://github.com/alpercandemir/undertow@v0.10.0
undertow --version
```

Expect `undertow 0.10.0`. To upgrade, run the same command with a newer [release](https://github.com/alpercandemir/undertow/releases). [Installation help](#troubleshooting)

Without uv, or to [export tests from scenarios](#first-review), use a virtual environment.

```sh
python3 -m venv "$HOME/.venvs/undertow"
. "$HOME/.venvs/undertow/bin/activate"
python -m pip install "undertow[pytest] @ git+https://github.com/alpercandemir/undertow@v0.10.0"
```

Undertow is not on PyPI.

## Compare through your own tests

For a Python project with pytest, one command is enough. There is no configuration and nothing to name.

```sh
undertow try
```

- **What it compares.** Your working tree, if it has changes, including new files that Git does not ignore. The output then says that uncommitted work is included. Otherwise `HEAD`.
- **What it compares with.** On a branch, the commit where the branch left the main branch. On the main branch, uncommitted work is compared with `HEAD`. Without any, `HEAD` is compared with the last commit you pushed, or its parent if everything is pushed.
- **How to choose other commits.** Use `--against` and `--head`. With either one, only committed sources are compared.
- **What happens to your files.** Nothing. Your files, index, stash and branches stay as they are. Git keeps the compared version as a temporary commit that no branch points to and removes it in a later cleanup.
- **What it adds.** If your build writes a version file that is not committed, such as `_version.py`, both versions get the copy from your working tree. The output names it. Other ignored files are never copied. [Details](architecture.md#generated-version-files)
- **Which Python it uses.** Your project's `.venv` or `venv` when there is one, otherwise the environment that runs Undertow. It needs Python 3.12 or later, pytest and your project's dependencies.
- **What it runs.** Your tests on both commits, then the affected tests again to confirm each difference. Changed functions that [cannot have side effects](architecture.md#inputs-close-to-observed-calls) also run alone with slightly different inputs. Each run may take up to ten minutes. See the [security notes](../SECURITY.md#local-trial).

| Section in the output | Meaning |
| --- | --- |
| Changed, and your tests still pass | A test received a different result and did not notice. Look here first. |
| Changed, and covered by tests in this change | A test that the change adds or edits receives a different result on the old code. |
| Changed, and an existing test now fails | A test from the old commit catches the difference. |
| Changed for inputs your tests do not use | No test makes this call. Undertow made it by slightly changing a recorded one. Check whether your callers can send such a value. |
| Existing tests that no longer pass | An old test fails without a different recorded result, or can no longer load. |
| Tests that fail on both versions | They stop early or never start, often because a dependency is missing. A change behind them stays hidden. |
| Changed, but no test reached it | Undertow has no evidence for these functions. |
| Not fully compared | Your tests make these calls, but Undertow could not compare them completely. The line gives the reason. If the input changed, compare the two results yourself. |

Exit 0 means the comparison ran, with or without differences. Exit 1 means that no call could be fully compared. The saved `report.json` holds every difference and both commit SHAs. `head.uncommitted` tells whether the head is a temporary commit of your working tree.

"No difference" covers only the calls that Undertow could compare and the new inputs that the output counts. `not_compared` in the report lists the other calls with the reason. `nearby.skipped` in the report explains why a changed function got no new inputs. Most methods and functions that use imports are skipped. To check other inputs, write a scenario as shown below.

### Keep a result as a test

`undertow try` numbers its findings. Keep the result you want with one command.

```sh
undertow keep old 1
```

`old` is the result shown as `before` and `new` is the one shown as `after`. You can leave out the number when there is only one finding. The command uses the last run, even if you have edited files since. It runs the test on both commits of that run and saves it only if it passes on your side and fails on the other one with the recorded result.

- **Where it goes.** Next to the test that made the call, as `test_NAME_kept.py`. If that name is taken, a number is added. No file is overwritten.
- **What it looks like.** One call and its result, such as `assert fee(100) == 0`. `True`, `False` and `None` are compared with `is`. If Python considers the two results equal, as with `0` and `False`, the test also checks the type. An exception becomes `with pytest.raises(ValueError):`.
- **What it does not check.** If the results were `0` and `5`, the test says `== 0` and would accept `False` later.
- **What it refuses.** Methods, async functions, generators, and arguments or results that are not short, plain values. It also refuses when a simple test cannot tell the two results apart. It then says why and saves nothing.
- **When the test fails right away.** If you keep `old` while your code still gives the new result, the output says that the test fails until you change the code.

Exit 0 means the test was saved or already exists. Exit 1 means nothing was saved. Exit 2 means the finding number is missing or wrong. For calls it refuses, write a scenario and [export a verified test](#first-review).

## First review

`undertow review` compares inputs that you choose, for calls that no test makes. Create two commits that return different values for an empty stock count.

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

Ask for a scenario, look at it, then run it. Without `--against`, Undertow compares the latest commit with its first parent.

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

Expect `base pass · head fail`. The verified test is in `.undertow/keep/test_undertow_regression.py`. See [how the type change affects a shopper](architecture.md#a-change-the-existing-tests-missed).

## Review your branch

Run these commands at the root of your project. They compare `HEAD` with the merge base of `main` and `HEAD`. Use the same `--against` throughout. Install the dependencies that both revisions need into the Undertow environment, and keep project sources off `PYTHONPATH`.

```sh
undertow init --against main
undertow doctor --against main
undertow review --against main --output .undertow/branch
undertow export --against main --evidence .undertow/branch --expect ask
```

- **`init`** reads the committed change without importing your project and writes `undertow.yml`, plus `undertow_probe.py` for Python. It never overwrites either. If several functions match, repeat it with `--target path/to/file.py::function`. In a mixed project add `--adapter python` or `--adapter javascript`. If nothing matches, write the files yourself.
- **`doctor`** checks Git, the configuration and the tools without running your project.
- **`review`** runs the committed code. The configuration and probe may have local edits. Read `summary.md`, and compare the [comparable cases](behavior-replay.md#coverage) with the plan.
- **`export`** saves a test for Python, JavaScript or TypeScript after checking it on both commits. `--expect ask` prompts. For scripts, use `--expect base` or `--expect head`, and `--finding FULL_ID` when there are several. `--draft-only` skips verification. Command and HTTP reviews end at the report.

Commit the scenario to reuse it, and add `.undertow/` to `.gitignore`.

### Write a scenario by hand

Suppose `shipping(total)` changed from `total >= 50` to `total > 50` and has no type annotation. Pick one total on either side of the threshold and one exactly on it. Save this as `undertow.yml`.

```yaml
version: 1
name: shipping
python:
  probe: ./undertow_probe.py
  modules: [shipping]
max_findings: 2
```

Save the [probe](behavior-replay.md#choose-inputs) beside it as `undertow_probe.py`. It returns what a caller would see. `modules` lets Undertow check that it loaded `shipping` from the commit under review.

```python
from shipping import shipping

CASES = {"below": 49, "threshold": 50, "above": 51}

def probe(total):
    return shipping(total)
```

For other projects, start from one of these files instead of the two above.

| What callers use | Example `undertow.yml` |
| --- | --- |
| An exported function | [JavaScript](../examples/javascript-replay/javascript/undertow.yml) or [TypeScript](../examples/javascript-replay/typescript/undertow.yml) |
| A command | [Python](../examples/command-replay/python/undertow.yml), [Node.js](../examples/command-replay/node/undertow.yml) or [C](../examples/command-replay/c/undertow.yml) |
| A local HTTP service | [Create an order](../examples/http-replay/undertow.yml) |

### Files, paths and settings

Each run writes a new directory under `.undertow/`, or the new directory you name with `--output`. Keep its files together, because `export` needs them.

| File | Use |
| --- | --- |
| `summary.md` | Outcomes, coverage and reasons for gaps |
| `report.json` | Exact commits, cases and finding IDs |
| `review.json` | Lets `export` check the report and reuse its settings |
| `verification.json` | Written by `export`. Both commits, both outcomes and the hash of the test |

`--repo` names the target root. Explicit `--config`, `--output` and `--evidence` paths resolve from the calling directory. Probe paths resolve from the target root.

`--repeats` (2–5, default 2), `--max-findings` (1–40, default 1 for Python and 40 otherwise) and `--timeout-ms` (1–8000 for each non-Python step, default 2000) override valid settings in the file. `export` reuses them from the review and does not replay. If a ref has moved, name the recorded commits or review again.

Exit 0 means the operation succeeded, even with findings or a skipped export. Exit 1 means unavailable, no suggestion, invalid evidence or a failed export. Exit 2 means invalid arguments or configuration, or an existing destination. A handled interruption exits 130.

## Install locally

Use a source checkout to run the shipped examples or to test your own changes to Undertow.

```sh
git clone https://github.com/alpercandemir/undertow.git
cd undertow
work=$(mktemp -d)
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install '.[pytest]'
undertow --version
```

Leave out `[pytest]` to replay without exporting Python tests. To build a wheel, see the [distribution check](../CONTRIBUTING.md#installed-command).

### Optional native tools

JavaScript scenarios need Node.js 24 or 26 on PATH. TypeScript, and `init` for either language, also need the locked TypeScript 5.9.3 compiler inside the Undertow environment.

```sh
adapter=$(python -IB -c 'import undertow.javascript as js; print(js.__path__[0])')
(cd "$adapter" && npm ci --ignore-scripts --no-audit)
```

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Command, schema or worker missing | Activate the intended environment and run `python -m pip check`. Reinstall if needed. |
| Missing `tarfile.data_filter` | Update Python and recreate the environment. Some older 3.11 builds lack it. |
| No single merge base | Fetch the relevant history, or name a shared commit with `--against`. |
| `undertow try` finds no pytest | Create a `.venv` in your project with Python 3.12 or later. Install pytest and the project's dependencies there. |
| `undertow try` says that a version file does not exist | Install your project from this folder, for example with `uv sync` or `pip install --editable .`. The build then writes the file. |
| No suggestion | Check that a supported declaration changed, or [write a scenario by hand](#write-a-scenario-by-hand). |
| Invalid configuration | Check the named property against the [schema](../schema/undertow-v1.schema.json). Use one adapter per file. Python cases live in the probe. |
| Unavailable or partial comparison | Read the case reasons in `summary.md`. Check imports, source paths and [time limits](behavior-replay.md#time-limits-and-isolation). |
| Failed verification | Read `verification.json`. A missing dependency, a different result or an unrelated assertion cannot verify a test. |
