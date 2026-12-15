# Session 13 · Local and pull request reviews

> **Transition note · 2026-12-15** — The local adoption path below records the original showcase. [Session 15](15-actions-transition.md) makes GitHub Actions the single team experience.

Use the [project configuration](../adr/0003-project-configuration.md) and
[saved review](../adr/0009-installed-review.md) decisions. Keep the manual Action
available. Leave runtime behavior, release status and pilot inputs unchanged.

## Acceptance

- [x] Lead with a real PR, both observations and the reviewer's decision.
- [x] Separate the local CLI, automatic PR check and manual Python Action.
- [x] Exercise a copyable read-only workflow on a diverged branch, including
      local export from saved evidence and an unavailable comparison.

## Handoff

2026-12-15 · Started clean at `8cee5f5`. The local diff covers README, architecture,
behavior replay, engineering teams, roadmap, this plan, the [PR guide](../pull-requests.md),
[workflow](../examples/undertow-pr.yml) and [installed CLI checks](../../tests/installed_cli.py).

The first check found only manual workflow examples. The new PR job used the
target scenario and the exact PR head after the target advanced. An unavailable
comparison initially lost its summary on exit 1. The job now preserves complete
evidence on failure and skips incomplete uploads. Missing setup gave a diagnostic.

The pinned install and review steps ran locally against a payment PR with a
changed candidate probe. All six inputs were comparable. Only 100 changed from
0 to 5. Export from the saved files verified base. The stock demo compared 6/6
and verified base. Replaying HTTPX #3364 compared 3/3, found both changes and
verified head for `params={}`. The historical HTTPX suite was outside this check.

53 focused tests passed. The full suite ran 255 with two known expected failures
and no skips. All 30 installed checks passed, including three PR workflow checks.
The five examples passed 21 existing tests per side and verified the selected
outcomes. Actionlint, local links, public content and whitespace checks passed.

### Hosted follow-up

2026-12-15 · [Showcase PR #9](https://github.com/alpercandemir/undertow-showcase/pull/9)
used two dedicated branches and the unchanged example workflow. Opening the
draft triggered the [two existing tests](https://github.com/alpercandemir/undertow-showcase/actions/runs/49479366019)
and [Undertow](https://github.com/alpercandemir/undertow-showcase/actions/runs/49479365949#summary-152318783359).
Both jobs passed. The hosted summary showed 6/6 comparable, five unchanged and
the fee changing from 0 to 5 at 100 on `a34db23` → `e66334d`.

The downloaded archive matched GitHub's SHA-256. All three files matched
local output byte for byte. Exporting the base expectation from the download
verified both sides. Independent pytest runs passed 3/3 on base and 2/3 on
head with only the generated assertion failing. GitHub warned that the pinned
checkout and upload actions target Node 20 and ran them on Node 24.
Review those pins before wider rollout. The PR remains a synthetic example
outside the adoption pilot. Neither default branch changed.
