# What a project's own tests reveal

**This is the set we improved the command on. The fair numbers are 8 of 20 and 10 of 19, from the [first](heldout.md) and [second](heldout-2.md) independent evaluation.**

`undertow try` takes no input. We ran it on the 20 frozen Click and HTTPX pull requests from the [historical benchmark](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/evaluation/benchmark.md), which label 18 behavior changes. The run used Python 3.12.13 on macOS on 22 December 2026. [Recorded reports](results/try-historical.json) · [Labels](historical.json) · [Runner](try_benchmark.py)

The recorded reports replace made-up logins from the HTTPX tests with `<redacted>`.

| Approach | Input someone had to write | Labels seen | Control pull requests with a report |
| --- | --- | ---: | ---: |
| Generated inputs | None | 0 / 18 | 0 / 4 |
| Four probes | One probe per API | 6 / 18 | 0 / 4 |
| **`undertow try`** | **None** | **14 / 18** | **0 / 4** |
| GitHub Copilot CLI, reading the source | A review prompt | 17 / 18 | 1 / 4 |

The first, second and fourth rows come from the [earlier runs](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/evaluation/benchmark.md). Copilot saw more of the labels. It read the code and described what should happen, and [27 of its 39 examples](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/evaluation/benchmark.md#november-24-results) were accurate. Undertow reports only results that both commits produced and then produced again.

## What it saw

| Pull request | Labels seen | How |
| --- | ---: | --- |
| HTTPX #2998 | 1 / 1 | **An existing test received the change and still passed.** `iter_text()` stopped yielding a final empty string. Copilot did not report this label. |
| HTTPX #3367, #3373 | 4 / 4 | Existing tests failed on the new code. Tests in the change showed the remaining results. |
| Click #2365, #2604, #2846, #2930, #2935, #2972, #3004 and HTTPX #3116, #3178 | 9 / 9 | Tests added or edited by the change received a different result on the old code. |
| Click #2680 and HTTPX #3364, #3377, #3378 | 0 / 4 | No test made the relevant call. #3364 needs an empty dictionary and #3378 needs a method passed as bytes. #2680 changes when a callback runs and #3377 changes when a module loads. Neither is a returned value. |

HTTPX #3377 did show a different change. Its head reports version 0.27.2 where its base reports 0.28.0, and no test noticed.

A comparison took 6 to 26 seconds and covered between 4,249 and 8,707 calls.

## Limits of this result

- We improved the command after seeing its first results on these same pull requests. This is not a held-out test. The [independent evaluation](heldout.md) is.
- One reviewer, an AI assistant that also wrote the command, matched the reports to the labels. No maintainer has checked them.
- Most labels were visible because the pull request included a test for its own change. A change without tests gives Undertow less to observe.
- Both projects have thorough suites. Expect less from a project with few tests. Undertow names changed functions that no test reached.
- Of the [five replay examples](replay-examples/README.md), it finds `stock-feed` through the tests and `credit-split` through a nearby input. The other three change methods, which it does not try with new inputs.

## Inputs close to the tests

The recorded reports predate [nearby inputs](../docs/architecture.md#inputs-close-to-observed-calls). We ran the four control pull requests again with them on 22 December 2026. All four still report no difference. That says little about false reports, because no function in them passed the safety check and no new input was tried.

Reading the source of all 20 pull requests shows how far the feature reaches.

| Functions | Number | Pass the safety check |
| --- | ---: | ---: |
| Changed in the 20 pull requests | 32 | 1 |
| All of Click at `1a4d8c1` | 440 | 4 |
| All of HTTPX at `41597ad` | 430 | 11 |

Of the 32 changed functions, 26 are methods. The one that passes is `percent_encoded` in HTTPX #3373, whose labels the tests already showed. **So nearby inputs add no label here, and the result stays at 14 of 18.** They help projects that keep calculations in standalone functions, such as `credit-split`. We have not measured how common those are.

## Repeat it

Run this from the Undertow root.

```sh
mkdir -p .undertow/eval-repos/pallets .undertow/eval-repos/encode
git clone --bare https://github.com/pallets/click.git .undertow/eval-repos/pallets/click.git
git clone --bare https://github.com/encode/httpx.git .undertow/eval-repos/encode/httpx.git

work=$(mktemp -d)
uv venv --python 3.12 "$work/venv"
uv pip install --python "$work/venv/bin/python" -r evaluation/product-value-requirements.txt .
"$work/venv/bin/python" -B evaluation/try_benchmark.py --repos .undertow/eval-repos --output "$work/try.json"
```
