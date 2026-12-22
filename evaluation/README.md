# Evaluation and reproducibility

Choose the evidence that matches your question. Controlled examples demonstrate behavior under known conditions. Only prospective reviews can tell us whether a maintainer changed a decision.

| Question | Where to start |
| --- | --- |
| Can I reproduce a difference locally? | [Five runnable examples](replay-examples/README.md), [Click stdin](click-replay.md) and [HTTPX query parameters](../docs/behavior-replay.md#replay-an-httpx-query-change) |
| What do a project's own tests reveal without any input? | [Zero-input comparison](try.md) |
| What did existing tests miss? | [Historical benchmark](benchmark.md), [comparison protocol](competitive-pilot.md) and [Click option cases](click-options-pilot.md) |
| How does GitHub review handle missing inputs and test choices? | [Hosted observations](evidence/23-hosted-evidence.json), [local checks](evidence/23-local-evidence.json) and [migration](../docs/actions-migration.md#tested-transition) |
| Do maintainers use the results? | [External pilot](maintainer-replay-pilot.md), [assessment form](maintainer-assessment.md) and [internal pytest pilot](pytest-export-pilot.md) |

## GitHub preview

The tested [workflow](https://github.com/alpercandemir/undertow/commit/d298be5e9549b038e4cb4d0c8fb1b543705b411d) used [this engine](https://github.com/alpercandemir/undertow/commit/3116da23cb3e0cde1506ce9ca4c14b148f6b5b89). Eleven synthetic reviews planned 38 cases. All 35 attempts compared, with 26 matches and nine confirmed differences. Three cases were unavailable before execution. Repeated scenarios count more than once. Two rollback controls are separate.

Automatic review generated no tests. Each of two explicit choices added one verified test. Independent project CI passed for the head choice. Preserving base required an author fix. A skipped choice and a stale reference left the branch unchanged. Command and HTTP findings offered no test. An excluded file still produced partial coverage after a fix.

As of 15 December 2026, neither external project had enrolled. All ten prospective reviews and ten internal pilot slots remained open. Independent first-use time, demand and follow-through remain unknown. Real fork exclusion has yet to be verified.

## Repeat the checks

Run the [contributor checks](../AGENTS.md#checks-from-the-repository-root) with Git history available. Keep new outputs separate from the [recorded evidence](evidence/). The [discovery fixtures](automatic_discovery.py) and [reliability matrix](actions_reliability.py) expose their inputs through `--help`. For the matrix, supply the candidate wheel and all wheels for the pytest extra in a fresh directory. Use its generated caller, the exact engine commit and the workflow commit.

```sh
python3 -B evaluation/actions_reliability.py --wheels "$wheels" --caller "$build/undertow.yml" \
  --engine "$engine" --revision "$workflow" --output "$(mktemp -d)/matrix"
```

## Historical source benchmark

The following commands score the earlier source-inspection worker. For runtime replay, start with the examples above.

From a checkout of Undertow with the release commit in Git history, create bare clones under an ignored local directory. Use Python 3.11+ and Git. The runner uses the worker from the released Git object and reads only committed source from the target repositories.

```sh
mkdir -p .undertow/eval-repos/pallets .undertow/eval-repos/encode
git clone --bare https://github.com/pallets/click.git .undertow/eval-repos/pallets/click.git
git clone --bare https://github.com/encode/httpx.git .undertow/eval-repos/encode/httpx.git

python3 evaluation/run.py run --repos .undertow/eval-repos --output .undertow/eval-local
python3 evaluation/run.py score .undertow/eval-local/run.json
python3 evaluation/run.py score evaluation/baselines/v0.3.0-local.json
```

Each run requires a new output directory and retains the Markdown and JSON worker reports alongside `run.json`. The run record binds results to the case manifest, release commit, requested mode, actual mode and per-finding fingerprints. An unavailable comparison remains in the record and gives the run a nonzero exit status. To compare a future Undertow revision, pass its trusted full commit SHA with `--revision` and reuse the frozen manifest.

To measure an unreleased change, use `--working-tree` from its trusted checkout. This snapshots the worker once and records its SHA-256.

```sh
python3 evaluation/run.py run --repos .undertow/eval-repos --output .undertow/local-rerun --working-tree
python3 evaluation/run.py score .undertow/local-rerun/run.json
```

For a Gemini run, set `GEMINI_API_KEY` in your environment and add `--mode gemini` with a fresh output directory. The worker uses its configured default unless you pass `--model`. Gemini receives selected excerpts, names and filenames from the evaluated repositories. Compare matching case IDs and use each record's actual mode. The scorer excludes local fallback and comparisons with no model interpretation from Gemini denominators.

For private cases, keep the manifest, bare clones, reports and reviews in an ignored directory such as `.undertow/`. Pass `--manifest PATH` before the subcommand and lay out the clones as `owner/repository.git` under `--repos`. Local mode ignores any ambient Gemini key. Use Gemini only for source you are authorized to share with the provider.

## Label and adjudicate

1. Select cases before reading Undertow output. Use a fixed base/head pair and upstream tests, source or release notes to label material behavior. Record one ID per labeled outcome, the affected path, input, before/after outcomes and source evidence. Record `bug_fix`, `intentional_change`, `no_change` or `unverified` for the PR. Track runtime controls and exclude uncertain PRs from control counts. Set each outcome's `supported` flag from the frozen worker's documented patterns before running the benchmark.
2. Review each finding against the cited source and its example. For `score --adjudications PATH`, use a JSON object keyed by case ID, then by finding fingerprint from `run.json` in report order. Each value has a `verdict` of `correct`, `incorrect` or `unverified`. A correct finding also has `changes` containing the IDs it establishes and `concrete` as a Boolean for a concrete input with accurate outcomes on both revisions. Use an empty `changes` list for a verified finding outside the original labels. Missing verdicts remain unverified.
3. Report precision over adjudicated findings and signal quality over the same denominator. Supported recall counts each matched supported outcome once. Recall and incorrect-finding rates use labeled PRs whose findings have all been adjudicated. Score an empty report as zero findings. Use the separate count of unavailable comparisons when interpreting results. Record actions only when a reviewer can link a finding to a test, fix, policy confirmation or release decision. Record model cost only from measured usage. Keep those observations with the run.


The [controlled fixtures](../tests/) include two known expected failures. An unexpected pass requires review. The [original assessments](../CONTRIBUTING.md#historical-reference) include the detailed historical results and runtime trial recipe.
