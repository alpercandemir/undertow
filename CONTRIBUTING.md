# Contributing

Start with the [development setup](#development-setup) and the [architecture and decisions](docs/architecture.md). Keep examples reproducible and use synthetic data. Explain what a reviewer would see, including gaps in coverage.

## GitHub Actions changes

For changes to [PR review](docs/pull-requests.md), test stale evidence and unavailable comparisons. Record the caller and reusable workflow revisions, effective permissions and reviewer-visible results. Protect the boundaries in [Security](SECURITY.md).

The [caller source](docs/examples/undertow-pr.yml) installs at
`.github/workflows/undertow.yml` in the **consumer**. The same path in
Undertow retains the legacy callee for compatibility. Keep
the old input contract and the [payment reference](tests/data/payment/session14.json)
under test. The [candidate workflow](.github/workflows/release.yml)
generates a caller pinned to its own commit for external validation.

```sh
python3 -B -m unittest discover -s tests -p test_actions_distribution.py -v
python3 -B -m unittest discover -s tests -p test_replay_comment.py -v
python3 -B -m unittest discover -s tests -p test_decision.py -v
python3 -B -m unittest discover -s tests -p test_adoption.py -v
python3 -B -m unittest discover -s tests -p test_writer.py -v
python3 -B -m unittest discover -s tests -p test_actions_reliability.py -v
python3 -B -m unittest discover -s tests -p test_project_setup.py -v
python3 -B -m unittest discover -s tests -p test_automatic.py -v
actionlint .github/workflows/{ci,review,adopt,release,undertow}.yml docs/examples/undertow-pr.yml
```

The [selected test checks](docs/architecture.md#isolated-verification) use disposable
histories and a local GitHub transport. Verify normal project discovery,
the exact single-file diff and the expected-head race. Repeat the native
placement tests on both Node majors. Hosted acceptance requires separate
authorization and evidence.

## Development setup

Use Linux or macOS, Bash, Git with repository history, Python 3.11+ and IANA time-zone data. Start at the repository root. Follow the [environment setup and common checks](AGENTS.md#checks-from-the-repository-root) to install pytest 8.3.5, jsonschema 4.25.1 and PyYAML 6.0.3 in a temporary environment. The evaluation suite reads a pinned Git object. [CI](.github/workflows/ci.yml) runs unittest discovery, including the contract suite and matrix below, and the five replay examples.

## Zero-input comparison

Tests for [`undertow try`](docs/architecture.md#observed-calls) and [`undertow keep`](docs/architecture.md#kept-tests) run the commands in disposable repositories and need Python 3.12 or later. After changing the recorder, also repeat the [historical run](evaluation/try.md#repeat-it) and check that the four control pull requests stay silent.

```sh
python3 -B -m unittest discover -s tests -p test_try.py -v
python3 -B -m unittest discover -s tests -p test_keep.py -v
```

## Installed command

Use a temporary Python environment with `python3 -m pip install build`, Git, cp, npm and Node.js 24 or 26. Run the following on each Node major.

```sh
bash scripts/check-install.sh
```

The [check](scripts/check-install.sh) builds a local source archive and a wheel from it, installs the wheel with the pytest extra, checks requirements and installs the locked compiler inside that disposable environment. It runs [installed tests](tests/installed_cli.py) from the extracted archive outside the checkout with isolated Python. Tests temporarily remove dependencies and package files within that environment. Keep this separate from ordinary discovery. Installed workflow checks access public PyPI and npm with small synthetic projects. They include missing and conflicting dependency controls. No upload is involved.

Check the [local demo](docs/installation.md#first-review) in a new environment. Record prerequisite time separately. Measure from the start of [installation](docs/installation.md#install-for-your-project) through review and export. Record whether you used the pinned GitHub revision or the [local checkout](docs/installation.md#install-locally). Check the six inputs, numeric zero and boolean false, both commits and both proofs. Keep generated artifacts outside the checkout. See [the receipt decision](docs/architecture.md#evidence-and-identity).

## Adapter contract

Run the v1 checks in isolation with the following command. The [adapter author guide](docs/adapters.md) explains how to run the reusable checks against another adapter.

```sh
python3 -B -m unittest discover -s tests -p 'test_adapter_contract.py' -v
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/python_contract.py"
python3 -B -m unittest discover -s tests -p 'test_python_adapter.py' -v
python3 -B -m unittest discover -s tests -p 'test_coordinator.py' -v
```

Keep the checkout wrappers, `src/undertow/` and `protocol/v1.schema.json` together. The wrappers find the package relative to their own location under `python3 -IB`. For direct imports use [the coordinator example](docs/adapters.md#run-a-comparison-through-the-coordinator). The two live [evaluation runners](evaluation/replay_sources.py) hash the wrapper, package, schema and relevant probes. Keep frozen worker revisions and saved results intact.

## Command replay

Run the [command guide](docs/command-replay.md) from this checkout. Keep the [v1 configuration schema](schema/undertow-v1.schema.json) with the package. Test configuration and diagnostics, the production v1 worker, the checkout report and the three [fixture projects](examples/command-replay/) with these checks.

```sh
python3 -B -m unittest discover -s tests -p 'test_command*.py' -v
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/command_contract.py"
python3 -B -m unittest discover -s tests -p 'test_command_fixtures.py' -v
```

The fixture suite creates two commits per project. Expect exactly one change at 50, both controls unchanged and the dirty build untouched. Node.js and a C11 compiler named `cc` are optional locally. Missing tools skip their respective fixtures. The Ubuntu CI step checks both versions and runs all three. Python probe replay, verification and the five existing examples require no additional language runtime or YAML parser.

## Local HTTP replay

Follow the [order example](docs/http-replay.md#try-the-example) with the common Python dependencies and IPv4 loopback sockets available. Run the production worker, schema, checkout and cleanup tests and the shared v1 contract.

```sh
python3 -B -m unittest discover -s tests -p 'test_http*.py' -v
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/http_contract.py"
```

Expect one finding for the entire create and read sequence, status 201 then 200 on both sides, and numeric zero changing to null. Inspect both commits, the six starts and the repeated evidence ID. Confirm that a changing request ID alone yields no finding and incomplete requests have no partial observation. Check listener, process and storage cleanup on interruption. Use local synthetic services only.

## Native JavaScript and TypeScript

Use Node.js 24 or 26 with the [Python test environment](AGENTS.md#checks-from-the-repository-root). Install only the adapter's locked compiler. The [guide](docs/javascript-replay.md) runs the [query projects](examples/javascript-replay/) from scratch and walks through editing a suggestion.

```sh
node --version
npm ci --prefix src/undertow/javascript --ignore-scripts --no-audit
node src/undertow/javascript/node_modules/typescript/bin/tsc -v
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/javascript_contract.py"
python3 -B -m unittest discover -s tests -p 'test_javascript*.py' -v
```

Run the same commands on Node 24 and 26. The built-in [node:test runner](docs/architecture.md#isolated-verification) follows the Node version. The [standalone commands](docs/javascript-replay.md#run-the-saved-test-independently) cover JavaScript source and a clean TypeScript emit. For focused generation, verification and checkout checks run

```sh
python3 -B -m unittest discover -s tests -p 'test_javascript_adapter.py' -k NativeProof -v
python3 -B -m unittest discover -s tests -p 'test_javascript_export.py' -v
```

The [export suite](tests/test_javascript_export.py) starts with two commits. A head setup failure must leave the base choice unverified. With valid setup the exact same input must produce a head assertion failure with the recorded empty string. Check the proof hashes, chosen pass, actual value on the opposite side and absence of a saved test on refusals. The [protocol tests](tests/test_javascript_adapter.py) exercise late errors, draft edits, dependency failures, build provenance and cleanup.

Expect TypeScript 5.9.3, six shared checks and no skips in the native suite. The [CI matrix](.github/workflows/ci.yml) runs both Node majors. Ordinary discovery skips native runtime tests without a supported Node and skips compiler fixtures when the adapter dependencies are absent. The schema and checkout diagnostics still run. For a new runtime, check source identity, imports, typed observations, unsupported values, timeouts, process cleanup, discovery and both committed sides before widening support.

With the locked compiler installed, run the [synthetic discovery corpus](evaluation/automatic_discovery.py)
using `python3 -B evaluation/automatic_discovery.py --output "$(mktemp -d)/cases"`.
It records automatic results first, then adds one reviewed witness per pair.
Report the two denominators separately. Keep historical runs in other directories.

## Replay reliability matrix

Run the [matrix](tests/test_replay_reliability.py) independently with the same environment.

```sh
python3 -B -m unittest discover -s tests -p 'test_replay_reliability.py' -v
```

Each CLI check creates a disposable Git history and compares the terminal, JSON and Markdown with the files left by review. The timeout check takes about eight seconds. Read the [case reasons and denominator](docs/behavior-replay.md#coverage) even when the exit code is zero.

| Branch review | Replay status | Comparable / attempted | Exit and evidence |
| --- | --- | --- | --- |
| Matching control | `no_observed_difference` | 1/1 complete | 0, report pair only |
| Add an unsupported return | `no_observed_difference` | 1/2 partial | 0, report pair only |
| Unsupported return alone | `unavailable` | 0/1 partial | 1, report pair only |
| Batch timeout | `unavailable` | 0/0, no percentage | 1, report pair only |
| Later change requires an earlier marker | `unavailable` | 1/2 partial | 1, unconfirmed case, no test |
| Two changes, skip after selection | `observed_difference` | 2/2 complete | 0, report pair only |
| Same changes plus control and unsupported return | `observed_difference` | 3/4 partial | 0, verified numeric zero on base or TypeError on head |
| Unrelated assertion during pytest | `observed_difference` | 1/1 complete | 1, failed verification record and logs, no test |

The Action checks run the [composite Bash step](actions/behavior-replay/action.yml) with local runner files. All three statuses can accompany step success. A complete pair supplies the summary and upload directory. Losing either file gives an unavailable summary and no directory. These checks inspect the upload condition and path locally. Hosted dispatch and artifact delivery remain separate checks.

<a id="reference-commands-for-the-python-migration"></a>

## Reproduce a Python review

Use the [five examples](evaluation/replay-examples/README.md) to exercise generated inputs. The following commands retain one branch review, an exact-SHA comparison and a separate draft from its report. Use fresh output on each run.

```sh
work=$(mktemp -d)
python3 -B evaluation/replay-examples/run.py --output "$work/examples"
repo="$work/examples/stock-feed/project"
probe=evaluation/replay-examples/stock-feed/probe.py
python3 -IB actions/behavior-replay/review.py --repo "$repo" --against 'HEAD^' --head HEAD \
  --probe "$probe" --probe-module stock_feed --expect base --output "$work/review"
python3 -IB actions/behavior-replay/discover.py --repo "$repo" \
  --base "$(git -C "$repo" rev-parse 'HEAD^')" --head "$(git -C "$repo" rev-parse HEAD)" \
  --probe "$probe" --probe-module stock_feed --output "$work/exact"
python3 -IB actions/behavior-replay/write_test.py --report "$work/exact/report.json" \
  --probe "$probe" --expect base --output "$work/draft.py"
cmp "$work/exact/report.json" "$work/review/replay/report.json"
cmp "$work/draft.py" "$work/review/test_undertow_regression.py"
cat "$work/review/verification.json"
```

Expect numeric zero on base and false on head for `probe(2)`. Four of six planned cases compare. Only branch review verifies the test here. Its record should show base pass and head fail. The [focused suite](tests/test_behavior_replay.py) also checks named probes, selection by full ID and saved v1/v2 reports.

When reporting a problem, include both commit IDs, a shareable probe, the selected finding and the outcomes on each revision. Exclude secrets and private inputs. See the [replay guide](docs/behavior-replay.md), [product benchmark](evaluation/benchmark.md) and [showcase](https://github.com/alpercandemir/undertow-showcase).

## Historical reference

The [earlier design records and development notes](https://github.com/alpercandemir/undertow/tree/55588a10a84d8cadd4cf61ee86e6e914a8249cbf/docs) and [original assessments](https://github.com/alpercandemir/undertow/tree/55588a10a84d8cadd4cf61ee86e6e914a8249cbf/evaluation) remain available at the last revision before consolidation. Use that checkout to interpret paths in frozen evidence. Keep new results separate from the [evaluation corpus](evaluation/README.md).
