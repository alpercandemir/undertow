# Working on Undertow

Undertow compares caller-visible behavior across two committed revisions. A reviewer chooses the contract. Preserve the distinction between a reproducible difference and a bug.

## Working agreements

1. Inspect `git status --short --branch` and existing diffs before editing. Preserve unrelated work, including untracked files.
2. Consult the [glossary](GLOSSARY.md), [architecture and decisions](docs/architecture.md) and the relevant [pull request](docs/pull-requests.md), [scenario review](docs/scenario-review.md) or [local](docs/installation.md) guide as needed. Check current behavior against the checkout.
3. Work in small reviewable changes. Reproduce one behavior at a public boundary, see the test fail for the intended reason, implement the smallest fix and repeat. Characterize existing behavior before moving it.
4. Record consequential decisions and their rationale in the relevant architecture section. Run the checks below and any task-specific checks. Report results, limitations and remaining gaps.

## Checks from the repository root

Use Git and a current Python 3.11+. Install pytest 8.3.5, jsonschema 4.25.1 and PyYAML 6.0.3 in the same environment for the full suite. For a fresh environment on Linux or macOS use a temporary directory outside the checkout.

```sh
work=$(mktemp -d)
python3 -m venv "$work/venv"
. "$work/venv/bin/activate"
python3 -m pip install 'pytest==8.3.5' 'jsonschema==4.25.1' 'PyYAML==6.0.3'
```

```sh
python3 -B -m unittest discover -s tests -p 'test_behavior_replay.py' -v
python3 -B -m unittest discover -s tests -v
python3 -B evaluation/replay-examples/run.py --output "$(mktemp -d)/examples"
python3 -B scripts/public-check.py
git diff --check
```

The [command fixtures](CONTRIBUTING.md#command-replay) use Node.js and a C compiler when available. The [native adapter checks](CONTRIBUTING.md#native-javascript-and-typescript) use Node.js 24 or 26 and the adapter's locked TypeScript install. Python probe replay needs none of these tools or PyYAML. The examples need IANA time-zone data. Use `--case stock-feed` for a quick check. Inspect both revisions and test outcomes when changing replay or export. The public check includes untracked files. Distinguish pre-existing failures from new ones and report both. Keep generated evidence in temporary storage or ignored `.undertow/`. See [contributing](CONTRIBUTING.md) and [CI](.github/workflows/ci.yml).

## Invariants

- Use trusted revisions and reviewed scenarios. A temporary tree does not sandbox executed code. Follow [SECURITY.md](SECURITY.md). Exclude credentials and private inputs from reports, fixtures and logs.
- Preserve exact commit identities, scenario identity, repeatability, isolation and type distinctions such as zero versus false. Account for unavailable comparisons and limitations explicitly.
- Save a verified test only after it passes on the chosen side and fails at its assertion with the recorded outcome on the other. Keep draft generation distinct from verification.
- Keep historical evidence and frozen pilot inputs reproducible. They live in the Git tag [`evaluation-archive-2026-12-22`](https://github.com/alpercandemir/undertow/tree/evaluation-archive-2026-12-22/evaluation). Never move or delete that tag. Write new results separately. Keep changes to runtime-specific behavior within its adapter as the migration proceeds.
- Use English for all repository content. Keep documentation synchronized with shipped behavior.
