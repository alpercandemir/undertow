# Install Undertow and review a project

Start with the [two-commit quickstart](../README.md#first-review). Use Linux or macOS, Git, cp, a current Python 3.11+ with venv, pip and `tarfile.data_filter`, and trusted tools on PATH. Choose a disposable environment without credentials. Replay, preparation and verification run code from both revisions with your permissions. Read [Security](../SECURITY.md).

## Install locally

From this source tree, create a virtual environment outside the target project. The source archive includes the guides, examples and linked reference files. Checks that read Git history still require a checkout. The local install builds a wheel. It includes the schemas, workers, native sources and npm lockfile. No package publication is required.

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install '.[pytest]'
undertow --version
undertow --help
```

Use `python -m pip install .` for replay without pytest. pip installs jsonschema 4.25.1 and PyYAML 6.0.3. Building uses Hatchling. Allow network access for installation or supply a local package cache. Install dependencies needed by both Python revisions in the same environment. Keep project sources out of PYTHONPATH.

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

From the project root with the environment active, choose a locally available reference such as main. The candidate defaults to HEAD. Leave out `--against` to use the candidate's first parent. Supply the same refs throughout. Review the suggested files before running project code.

```sh
undertow init --against main
undertow doctor --against main
undertow review --against main --output .undertow/branch
```

- **init** examines committed changes without importing your project. One supported declaration yields an editable undertow.yml and, for Python, undertow_probe.py. Inspect the module, function and sample inputs. If several qualify, repeat with `--target path/to/file.py::function` from the list. Limit mixed projects with `--adapter python` or `--adapter javascript` (includes TypeScript). Existing configuration is preserved. An existing probe blocks generation. No eligible target means no suggestion. Use an explicit [Python probe](behavior-replay.md), [JS or TS export](javascript-replay.md#supply-a-scenario), [command](command-replay.md#configure-one-scenario) or [HTTP sequence](http-replay.md#configure-undertowyml).
- **doctor** checks Git, the merge base, uncommitted files, configuration and selected prerequisites. It checks tools without starting the target, building it or importing its dependencies. An optional missing pytest or compiler can leave replay available.
- **review** resolves one merge base and the candidate to exact commits. The reviewed file and Python probe can have local edits. Builds and calls use committed sources. Explicit `--repo` points at the target root from elsewhere. Explicit `--config`, `--output` and `--evidence` paths resolve from the calling directory. The default file is REPO/undertow.yml. Probe paths are relative to REPO.
- A valid file overrides defaults. On doctor and review, `--repeats` (2–5, default 2), `--max-findings` (1–40, default 1 for Python and 40 otherwise) and `--timeout-ms` (1–8000 per non-Python step, default 2000) override the file. The coordinator still limits each call and the overall comparison. Invalid settings fail even if overridden.

Read the observations and [comparable coverage](behavior-replay.md#coverage) before choosing an expectation. A finding can be intentional. Unavailable comparisons establish no equality. The report directory contains report.json, summary.md and review.json. The last file records checksums and numeric overrides. Keep the original configuration and probe. Treat the directory as trusted local evidence. Checksums detect mismatches and do not authenticate its author.

## Keep one finding

For JavaScript and TypeScript, keep object keys in the reviewed argument order, including nested objects. If an older review predates the key order check and contains any argument object with multiple keys, run a fresh review before exporting a draft or verified test.

For Python or JS/TS, this command shows the saved findings, prompts for a selection if necessary, then asks for base or head. Skip, blank or end of input leaves just the review.

```sh
undertow export --against main --evidence .undertow/branch --expect ask
```

For automation, use `--expect base` or `--expect head` and add `--finding FULL_ID` when more than one finding exists. Only `ask` reads stdin. Repeat any explicit repository, configuration and revision options. Export recovers numeric overrides from the review. It uses the saved finding without repeating replay. If a ref moved, review again or name the recorded commits explicitly. Historical checkout reports use their [original readers](behavior-replay.md#behavior-report-schema).

Both review and export create fresh directories under REPO/.undertow by default. Each accepts a new `--output` directory. A verified export includes verification.json and either test_undertow_regression.py or regression.test.mjs. Check the two SHAs, evidence ID, draft hash, chosen pass and assertion failure with the recorded opposite observation. Run your ordinary suite separately. Use `--draft-only` for draft.py or draft.test.mjs without verification. Command and HTTP reviews end at evidence.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Command missing or schema or worker unavailable | Activate the intended environment and reinstall the local wheel there. Use `python -m pip check`. |
| Missing tarfile.data_filter | Check `python3 -c "from tarfile import data_filter"`. Update Python and recreate the environment if this fails. Some older 3.11 builds lack filtered extraction. |
| No single merge base | Check both refs and fetch the relevant history. For unrelated histories or multiple common ancestors choose an explicit shared commit as the reference. |
| No suggestion | Confirm a supported declaration changed in both committed trees. Review the example files above and provide a scenario manually. |
| Invalid configuration | Check the indicated property against the [schema](../schema/undertow-v1.schema.json). Supply one adapter per file. Python cases live in the probe. |
| Unavailable or partial comparison | Read the case reasons in summary.md. Check imports, preparation, source paths, fixture reset and [timeouts](architecture.md#confirming-a-difference). A small batch helps stay within the deadline. |
| Failed verification | Inspect verification.json. A missing dependency, unexpected observation or unrelated assertion cannot verify the selected outcome. For native projects also check the runner and clean build. |
| Existing output, edited evidence or interrupted run | Preserve the old directory. Retry with a fresh destination. Recreate an incomplete review before export. |

Exit 0 means the requested operation succeeded, including an explicit skip or preserving existing configuration. Findings also exit 0. Exit 1 means unavailable, no suggestion, invalid evidence or failed export. Exit 2 means invalid arguments, invalid configuration or a destination collision. Handled interruption exits 130.
