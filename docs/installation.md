# Local reference for contributors

For pull requests, [set up GitHub Actions](pull-requests.md). The commands below reproduce reviews outside Actions.

Use Linux or macOS, Git, `cp` and a current Python 3.11+ with venv, pip and `tarfile.data_filter`. Replay, preparation and verification run code from both revisions with your permissions. Use a [disposable environment without credentials](../SECURITY.md), trusted tools on PATH and public inputs.

## Install for your project

Run this from any directory.

```sh
python3 -m venv "$HOME/.venvs/undertow"
. "$HOME/.venvs/undertow/bin/activate"
revision=69ebbc312a46852b6c3b75e63c8840181cd994dc
python -m pip install "undertow[pytest] @ git+https://github.com/alpercandemir/undertow.git@$revision"
undertow --version
```

Expect `undertow 0.10.0`. [Installation help](#troubleshooting)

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

Expect `base pass · head fail`. The verified test is in `.undertow/keep/test_undertow_regression.py`. See [how the type change affects a shopper](architecture.md#a-change-the-existing-tests-missed).

</details>

In a new shell, reactivate that environment and check which commands are available.

```sh
. "$HOME/.venvs/undertow/bin/activate"
undertow --help
```

For Python, install the dependencies needed by **both** revisions into this environment. Keep project sources off `PYTHONPATH`. Undertow loads the code under review from Git. Use a separate environment per project if their dependencies conflict. For other workflows, check the [runtime requirements](#optional-native-tools).

## Install locally

Choose this alternative to run the examples that ship in the Undertow repository or to test local changes. If you already have the source, start in the Undertow root and skip the clone.

```sh
git clone https://github.com/alpercandemir/undertow.git
cd undertow
```

Run the following from the directory containing Undertow’s `pyproject.toml`. The dot in `.[pytest]` refers to that directory. The virtual environment lives outside both repositories.

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install '.[pytest]'
undertow --version
undertow --help
```

Use `python -m pip install .` for replay without pytest. pip installs jsonschema 4.25.1 and PyYAML 6.0.3. Building uses Hatchling. Allow network access for installation or supply a local package cache. With the environment active, change to your project root for [branch review](#review-your-branch).

The source archive includes the guides, examples and linked reference files. Checks that read Git history still require a checkout. The wheel includes the schemas, workers, native sources and npm lockfile.

To transfer a local build, run `python -m pip install build` and `python -m build --outdir "$work/dist"` at the source root. In the receiving environment install the wheel with `python -m pip install '/path/to/undertow-0.10.0-py3-none-any.whl[pytest]'`. See the [distribution checks](../CONTRIBUTING.md#installed-command).

### Optional native tools

Explicit JavaScript scenarios require Node.js 24 or 26 on PATH. For TypeScript or discovery of either language, use npm to install TypeScript 5.9.3 from the adapter lockfile. Run this in your dedicated Undertow environment. The subshell changes directory only for npm, which refreshes the adapter's own node_modules.

```sh
node --version
adapter=$(python -IB -c 'import undertow.javascript as js; print(js.__path__[0])')
(cd "$adapter" && npm ci --ignore-scripts --no-audit)
```

The [native guide](javascript-replay.md) describes supported module layouts and how to run a saved node:test file against a clean emit. [Command](command-replay.md) and [HTTP](http-replay.md) need the executables in your configuration. HTTP services must adopt the inherited listener.

## Review your branch

Start at the root of the project you want to review. These commands compare `HEAD` to the merge base of `main` and `HEAD`. Both refs and their history must be available locally. Use the same refs through export. Omit `--against main` throughout to compare `HEAD` with its first parent.

### Ask for a suggestion

For Python, JavaScript and TypeScript, run this once on a branch that changes a supported function. If you already have a scenario, go straight to [checking it](#check-and-run-the-scenario).

```sh
undertow init --against main
```

`init` examines committed changes without importing your project. It preserves an existing `undertow.yml` and refuses to overwrite a Python probe.

- **One match** produces an editable `undertow.yml` and, for Python, `undertow_probe.py`. Check the module, function and inputs.
- **Several matches** give you a list. Repeat the command with `--target path/to/file.py::function`, using a name from the list. For mixed projects, add `--adapter python` or `--adapter javascript` (includes TypeScript).
- **No supported change** means you can supply the files yourself. Command and HTTP reviews always start this way.

### Write a scenario by hand

Suppose both commits have a `shipping.py` file with a function called `shipping(total)`. The free shipping rule changed from `total >= 50` to `total > 50`. The function has no type annotation, so `init` can’t suggest inputs. Pick one total on either side of the threshold and one exactly on it.

Save this as `undertow.yml` in the project root. The [Python probe](behavior-replay.md#choose-inputs) calls the function. The module list lets Undertow check that it loaded `shipping` from the commit under review. The limit of two lets the review continue after the first difference.

```yaml
version: 1
name: shipping
python:
  probe: ./undertow_probe.py
  modules: [shipping]
max_findings: 2
```

Save this as `undertow_probe.py` beside the configuration. Adapt the import, cases and function call to your own API. Return the value a caller would observe.

```python
from shipping import shipping

CASES = {"below": 49, "threshold": 50, "above": 51}

def probe(total):
    return shipping(total)
```

For other kinds of projects, choose **one** of these example configurations in place of the two Python files.

| What callers use | Example `undertow.yml` | What to customize |
| --- | --- | --- |
| An exported function | [JavaScript](../examples/javascript-replay/javascript/undertow.yml) or [TypeScript](../examples/javascript-replay/typescript/undertow.yml) | Set the module and export. Each case is an argument list. `[]` omits the argument and `[{}]` passes an empty object. |
| A command | [Python](../examples/command-replay/python/undertow.yml), [Node.js](../examples/command-replay/node/undertow.yml) or [C](../examples/command-replay/c/undertow.yml) | Set the executable and arguments. `"{input}"` passes each case as one argument. Use [prepare](command-replay.md#configure-one-scenario) if you need a build. |
| A local HTTP service | [Create an order](../examples/http-replay/undertow.yml) | Configure a service that [adopts the listener](http-replay.md#service-lifetime-and-evidence), then select requests and public response fields. |

### Check and run the scenario

The configuration and probe can have local edits. Commit the **project code** you want to compare. `doctor` checks Git, configuration and prerequisites without starting the project, building it or importing dependencies.

```sh
undertow doctor --against main
undertow review --against main --output .undertow/branch
cat .undertow/branch/summary.md
```

In the Python example, 49 and 51 match. The only finding is the exact threshold.

```text
Case: threshold
Input: probe(50)
base: {"returned": "free"}
head: {"returned": "paid"}
```

Check [comparable coverage](behavior-replay.md#coverage) against the planned total. An unavailable case leaves the answer open. A reproducible difference can be intentional. If the new policy requires spending **more than** 50 for free shipping, [export a test](#keep-one-finding) and choose `head`.

### Reuse the setup

Commit the reviewed `undertow.yml` and any probe you want teammates to reuse. Add `.undertow/` to `.gitignore`. On later branches with the same scenario, run just the following after your ordinary tests.

```sh
undertow review --against main
```

Without `--output`, each run creates a new directory under `.undertow/` and prints its path. With `--output`, pick a fresh destination each time. Keep the following files together for export.

| File | Use |
| --- | --- |
| `summary.md` | Read outcomes, coverage and reasons for gaps. |
| `report.json` | Inspect exact commits, cases and finding IDs. |
| `review.json` | Let export check the report and recover numeric overrides. |

Keep the original configuration and probe. Use only evidence you trust. Checksums detect mismatches but cannot authenticate the author.

### Paths and overrides

Use `--repo` to name the target root from elsewhere. Explicit `--config`, `--output` and `--evidence` paths resolve from the calling directory. The default file is `REPO/undertow.yml`. Python probe paths are relative to the target root.

On `doctor` and `review`, `--repeats` (2–5, default 2), `--max-findings` (1–40, default 1 for Python and 40 otherwise) and `--timeout-ms` (1–8000 per non-Python step, default 2000) override valid file settings. The coordinator still limits each call and the overall comparison. Invalid settings fail even if overridden.

## Keep one finding

For Python or JS/TS, use the directory printed by `review`. The command below uses the [explicit output path](#check-and-run-the-scenario). Select a finding if prompted, then choose `base` or `head`. Enter `skip` or leave the answer blank to keep just the review.

```sh
undertow export --against main --evidence .undertow/branch --expect ask
```

In the shipping example, choosing `head` should print `base fail · head pass`. The saved test expects `"paid"` for 50. Inspect it and run it with your ordinary suite before adopting it.

For JavaScript and TypeScript, keep object keys in the reviewed argument order, including nested objects. If an older review predates the key order check and contains any argument object with multiple keys, run a fresh review before exporting a draft or verified test.

For automation, use `--expect base` or `--expect head` and add `--finding FULL_ID` when more than one finding exists. Only `ask` reads stdin. Repeat any explicit repository, configuration and revision options. Export recovers numeric overrides from the review. It uses the saved finding without repeating replay. If a ref moved, review again or name the recorded commits explicitly. Historical checkout reports use their [original readers](behavior-replay.md#behavior-report-schema).

Both review and export create fresh directories under REPO/.undertow by default. Each accepts a new `--output` directory. A verified export includes verification.json and either test_undertow_regression.py or regression.test.mjs. Check the two SHAs, evidence ID, draft hash, chosen pass and assertion failure with the recorded opposite observation. Run your ordinary suite separately. Use `--draft-only` for draft.py or draft.test.mjs without verification. Command and HTTP reviews end at evidence.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Command missing or schema or worker unavailable | [Activate the intended environment](#install-for-your-project) and run `python -m pip check`. Reinstall there if needed. |
| Directory `.[pytest]` is not installable | Run the local install from the Undertow source root or use the [GitHub install](#install-for-your-project) from your project. |
| Missing tarfile.data_filter | Check `python3 -c "from tarfile import data_filter"`. Update Python and recreate the environment if this fails. Some older 3.11 builds lack filtered extraction. |
| No single merge base | Check both refs and fetch the relevant history. For unrelated histories or multiple common ancestors choose an explicit shared commit as the reference. |
| No suggestion | Confirm a supported declaration changed between the commits or [write a scenario by hand](#write-a-scenario-by-hand). |
| Invalid configuration | Check the indicated property against the [schema](../schema/undertow-v1.schema.json). Supply one adapter per file. Python cases live in the probe. |
| Unavailable or partial comparison | Read the case reasons in summary.md. Check imports, preparation, source paths, fixture reset and [timeouts](architecture.md#confirming-a-difference). A small batch helps stay within the deadline. |
| Failed verification | Inspect verification.json. A missing dependency, unexpected observation or unrelated assertion cannot verify the selected outcome. For native projects also check the runner and clean build. |
| Existing output, edited evidence or interrupted run | Preserve the old directory. Retry with a fresh destination. Recreate an incomplete review before export. |

Exit 0 means the requested operation succeeded, including an explicit skip or preserving existing configuration. Findings also exit 0. Exit 1 means unavailable, no suggestion, invalid evidence or failed export. Exit 2 means invalid arguments, invalid configuration or a destination collision. Handled interruption exits 130.
