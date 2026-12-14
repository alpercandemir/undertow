# Working on Undertow

Undertow compares caller-visible behavior across two committed revisions. A reviewer chooses the contract. Preserve the distinction between a reproducible difference and a bug.

## Start a session

1. Read [the roadmap](docs/roadmap.md), [glossary](GLOSSARY.md) and the selected plan's decision records. For current behavior consult [the architecture](docs/architecture.md), [local guide](docs/behavior-replay.md) and the checkout. Planned commands and interfaces may not exist yet.
2. When asked for the next plan, follow the selection rules in the roadmap. Verify prerequisite changes are present in this checkout. Inspect `git status --short --branch` and existing diffs before editing. Preserve unrelated work, including untracked files.
3. Use the selected plan's tests, boundaries and acceptance criteria. Implement one session at a time unless the user asks otherwise. For a partial session resume from its evidence and first unmet criterion.
4. Work in small reviewable changes. Reproduce one behavior at a public boundary, see the test fail for the intended reason, implement the smallest fix and repeat. Characterize existing behavior before moving it. Record consequential changes of direction in [docs/adr](docs/adr/).
5. Run the checks below plus the plan's own checks. Document outcomes and remaining gaps using the [handoff procedure](docs/sessions.md#handoff). Stop after the selected plan.

## Checks from the repository root

Use Git with the repository history available and a current Python 3.11+. Install pytest 8.3.5, jsonschema 4.25.1 and PyYAML 6.0.3 in the same environment for the full suite. The evaluation suite reads a pinned Git object. For a fresh environment on Linux or macOS use a temporary directory outside the checkout.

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
- Keep historical evidence and frozen pilot inputs reproducible. Write new results separately. Keep changes to runtime-specific behavior within its adapter as the migration proceeds.
- Use English for public project content. Keep documentation synchronized with shipped behavior and the roadmap synchronized with the work actually completed.
