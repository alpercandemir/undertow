# Independent evaluation

A [second evaluation](heldout-2.md) repeats this with other projects and a later version.

**`undertow try` showed 8 of 20 known changes in projects it had never run on.** On [Click and HTTPX](try.md), which we used to improve the command, it showed 14 of 18. Expect a result closer to this page.

We chose 24 merged pull requests from four other projects and wrote down what each one changes for a caller. We committed that list in [`1096473`](https://github.com/alpercandemir/undertow/commit/10964738853b6c4285c668e2476ee6402e4dc0ee) before the first run and have not edited it since. The run used the command exactly as it was at that point. Version 0.10.0 adds [two fixes](#what-we-fixed-afterwards) that came later. [Labels and rules](heldout.json) · [Recorded reports](results/try-heldout.json) · [Runner](try_benchmark.py)

| Project | Changes shown | Controls with a report | Time per pull request |
| --- | ---: | ---: | ---: |
| marshmallow | 5 / 5 | 0 / 2 | 11 to 17 s |
| packaging | 3 / 6 | 0 / 2 | 109 to 121 s |
| Requests | 0 / 4 | 0 / 2 | 160 to 250 s |
| Rich | 0 / 5 | 0 / 2 | 26 to 34 s |
| **Total** | **8 / 20** | **0 / 8** | **11 to 250 s** |

Controls are pull requests without a behavior change. All 24 comparisons ran, so there is no project where Undertow could not run at all. The run used Python 3.12.13 on macOS on 22 December 2026, with three pull requests per project at the same time. One at a time should be faster.

## What it showed

| Pull request | Shown | Finding |
| --- | ---: | --- |
| marshmallow #3141 | 1 / 1 | Oversized dates raise `ValidationError` instead of `OverflowError`. |
| marshmallow #3140 | 1 / 1 | `Length(0, equal=3)` raises `ValueError`. |
| marshmallow #3084 | 2 / 2 | `TimeDelta` rejects `True` and oversized numbers. |
| marshmallow #3082 | 1 / 1 | A schema with an empty `data_key` loads. The label also names dumping, which the report does not show. |
| packaging #1403 | 1 / 1 | A backslash in a marker raises `InvalidMarker`. |
| packaging #1555 | 1 / 1 | The stable ABI tag becomes `abi3t`. |
| packaging #1610 | 1 / 1 | iPadOS leaves the generic platform tags. The new value comes from a stand-in in the project's test. |

Two findings showed real effects of these pull requests that our list did not name. `TimeDelta` also rejects `False` (#3084), and `Metadata.as_rfc822` raises `InvalidMetadata` (#1403).

## What it missed

We ran the test for each missed change again and read what Undertow recorded.

| Pull request | Missed | Reason |
| --- | ---: | --- |
| Requests #7505, #7502, #7433 | 3 | **The tests use a local server.** Its port differs on every run and is part of the URL and the response, so the calls never match or their results vary. |
| Requests #7429 | 1 | No test makes the call. |
| Rich #4079, #4075 | 2 | **The result is written to a stream.** `Console.print` returns `None` on both versions. |
| Rich #4076 | 2 | **A bug in Undertow**, [fixed afterwards](#what-we-fixed-afterwards). |
| Rich #4077 | 1 | The old `isatty` is inherited from Python's own `io` module. Undertow watches only project code, so it has nothing to compare. |
| packaging #1611 | 2 | The new function returns a generator object, and Undertow shows the object instead of its values. |
| packaging #1611 | 1 | The new test replaces a function that the old version does not have, so it stops before the call. |

## What we fixed afterwards

**Differences lost in some projects.** Rich keeps a `pytest.ini` inside `tests/`. Pytest then named the same test differently when Undertow repeated only the affected tests. The repeat found nothing under the first name, so the differences were dropped and wrongly counted as results that varied.

**Tests that never ran went unmentioned.** We noticed this while testing the [pull request workflow](../docs/pull-requests.md), not in this evaluation. A missing dependency could stop most tests on both versions while the output said only that nothing differed. Undertow now lists the tests that fail on both versions.

We ran all 24 pull requests again with both fixes, and the 20 from [Click and HTTPX](try.md). One result changed. Rich #4076 went from no finding to 7, which show its first label, so 0.10.0 shows **9 of 20** here. The controls still have no report. [Reports with the fixes](results/try-heldout-0.10.0.json)

**The fair number stays 8 of 20.** We wrote the first fix because of these pull requests, so they cannot judge it.

## False reports

By our rule, a false report is a finding on a control, or one that the pull request did not cause. There were none.

The rule is kinder than a reader would be. In packaging #1611, 6 of the 12 findings show values on one side and `<generator object>` on the other. The function did change how it returns them, but we ran those six calls on both commits and the caller gets the same values. Across the whole run that is 6 of 30 findings.

## Other approaches on the same pull requests

The older [automatic discovery](../docs/scenario-review.md) showed **0 of 20**. Its GitHub planner found one function it could call, in packaging #1403, and the inputs it generated gave equal results on both commits. `undertow init` found no supported change.

## Limits of this result

- An AI assistant that also works on Undertow chose the projects, wrote the labels and scored the reports. No maintainer of these projects checked them. Every labelled input was run directly on both commits, without Undertow, before the labels were frozen.
- Two labels are close calls. A stricter reader could reject packaging #1610 and count 7. A more generous one could accept the second label of packaging #1611, whose report shows the old `ValueError` but not the new value, and count 9.
- We chose the four newest suitable pull requests with a change and the two newest without one in each project. Twenty labels are too few to predict the rate for your project. The spread from 0 of 5 to 5 of 5 says more than the total.
- The controls mostly change annotations, formatting or comments. They say little about large refactorings.
- Before the first run we changed two selection rules. Release pull requests that only change a version number were skipped, and pull requests landed by rebase got the right base. Both are recorded in the [rules](heldout.json).
- Seven older Rich tests fail on both versions of its four changes in our environment, and so does the new test of #4079. A test that fails early can hide a change.

These pull requests are no longer unseen. A later version that improves on them needs new ones for a fair number.

## Repeat it

Run this from the Undertow root. Each project needs its own Python 3.12 environment, in a folder with the project's name, that contains the project and its test dependencies.

```sh
for name in psf/requests pypa/packaging marshmallow-code/marshmallow Textualize/rich; do
  git clone --bare "https://github.com/$name.git" ".undertow/eval-repos/$name.git"
done

python evaluation/try_benchmark.py --cases evaluation/heldout.json --repos .undertow/eval-repos \
  --environments path/to/environments --jobs 3 --output try-heldout.json
```

Use a Python that has Undertow installed at [`3b6197e`](https://github.com/alpercandemir/undertow/commit/3b6197efd14deac04f4074bdb2bac6a8effec809), the measured version. With `v0.10.0` you get the reports with the fixes.
