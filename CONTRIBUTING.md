# Contributing

Start with the [architecture and decisions](docs/architecture.md). Keep examples reproducible and use synthetic data. Explain what a reviewer would see, including gaps in coverage.

You need Linux or macOS, Bash, Git, Python 3.11 or later and IANA time-zone data. The [environment and the checks](AGENTS.md#checks-from-the-repository-root) that every change must pass are in AGENTS.md. [CI](.github/workflows/ci.yml) runs the same checks. The sections below add what each area needs. Run one test file with this command.

```sh
python3 -B -m unittest discover -s tests -p 'test_try.py' -v
```

## Zero-input comparison

[`undertow try`](docs/architecture.md#observed-calls) and [`undertow keep`](docs/architecture.md#kept-tests) are covered by `test_try.py` and `test_keep.py`, which need Python 3.12 or later. After changing the recorder, repeat the [historical run](evaluation/try.md#repeat-it) and check that the four control pull requests stay silent.

## README images

[`scripts/readme-images.py`](scripts/readme-images.py) draws the images in the README. The charts read their numbers from the tables in the [evaluation](evaluation/injected-bugs.md) pages. Run the script after changing one of them. `test_readme_images.py` fails if an image is out of date.

## GitHub Actions changes

The [pull request workflow](docs/examples/undertow-try.yml) is covered by `test_try_workflow.py`, which runs its own shell steps on a merge commit. It installs Undertow from the tag of the version in `pyproject.toml`, so change both together.

The other tests cover the [scenario review](docs/scenario-review.md). They are `test_actions_distribution.py`, `test_actions_reliability.py`, `test_automatic.py`, `test_project_setup.py` and `test_publisher.py`. Also run actionlint.

```sh
actionlint .github/workflows/{ci,review,release,undertow}.yml docs/examples/undertow-{pr,try}.yml
```

Cover stale evidence and unavailable comparisons, and protect the boundaries in [Security](SECURITY.md). A hosted trial needs separate authorization.

- `.github/workflows/undertow.yml` in this repository is a legacy callee for older callers. Keep its inputs and the [payment reference](tests/data/payment/session14.json) under test.
- `review.yml` pins the engine by commit, and the [example caller](docs/examples/undertow-pr.yml) pins `review.yml`. The publisher compares the two copies of `review.yml`, which may differ only in that pin. Changing the engine for callers therefore takes three commits: the change, the new pin in `review.yml`, then the new pin in the example. Merge them without squashing or rebasing, because that changes their IDs.
- The [release rehearsal](.github/workflows/release.yml) generates a caller pinned to its own commit.

## Installed command

```sh
python3 -m pip install build
bash scripts/check-install.sh
```

The [check](scripts/check-install.sh) builds a source archive and a wheel, installs the wheel in a disposable environment and runs the [installed tests](tests/installed_cli.py). It needs npm and Node.js 24 or 26, and it downloads small public packages from PyPI and npm. Nothing is uploaded.

## Adapter contract

Run the shared contract against the adapter you changed. Its entry points are `python_contract.py`, `command_contract.py`, `http_contract.py` and `javascript_contract.py`. The [adapter guide](docs/adapters.md#check-compatibility) explains the cases.

```sh
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/python_contract.py"
```

### Command replay

Run `test_command*.py`. The fixture suite creates two commits for each [example project](examples/command-replay/) and expects one change at 50. Node.js and a C11 compiler named `cc` are optional locally, and CI runs all three.

### Local HTTP replay

Run `test_http*.py` with IPv4 loopback sockets available. Check that an incomplete request leaves no partial result and that the listener, process and storage are cleaned up on interruption.

### Native JavaScript and TypeScript

Run `test_javascript*.py` on Node.js 24 and 26 after installing the adapter's locked compiler. Tests that need a missing tool are skipped, so check for zero skips.

```sh
npm ci --prefix src/undertow/javascript --ignore-scripts --no-audit
```

A setup failure on head must leave the base choice unverified. Before supporting a new runtime, check source identity, imports, typed results, timeouts and process cleanup on both commits.

## Replay reliability matrix

`test_replay_reliability.py` runs the checkout scripts and compares the terminal, JSON and Markdown with this table. Read the [case reasons](docs/behavior-replay.md#coverage) even when the exit code is zero.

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

<a id="reference-commands-for-the-python-migration"></a>

## Reproduce a Python review

These commands run the [five examples](evaluation/replay-examples/README.md), then repeat one of them as a branch review, as an exact comparison and as a separate draft.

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

Expect `0` on base and `false` on head for `probe(2)`, with four of six planned cases compared. Only the branch review verifies the test.

When reporting a problem, include both commit IDs, a probe you can share, the finding and the outcome on each revision. Exclude secrets and private inputs.

## Historical reference

The [evaluation archive](https://github.com/alpercandemir/undertow/tree/evaluation-archive-2026-12-22/evaluation) holds the earlier benchmark, its runners and the hosted evidence. The [first design records](https://github.com/alpercandemir/undertow/tree/55588a10a84d8cadd4cf61ee86e6e914a8249cbf/docs) are older still. Keep new results out of the [recorded runs](evaluation/try.md).
