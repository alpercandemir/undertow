# Second independent evaluation

**On new pull requests, `undertow try` showed 10 of 19 known changes. It also reported something on 3 of 8 pull requests that change no behavior.** The [first evaluation](heldout.md) showed 8 of 20 and had no such report.

This run measures the version after 0.10.0. That version compares calls to local servers on random ports and shows the values of returned generators. We wrote both changes because of the first evaluation, so its pull requests cannot judge them.

**The two changes made no difference here.** 0.10.0 shows the same 10 changes and reports something on the same 3 pull requests. None of the 19 changes depends on a port or a returned generator. The result is higher than 8 of 20 because the pull requests are different, not because Undertow got better. [Reports with 0.10.0](results/try-heldout-2-0.10.0.json)

We chose 24 merged pull requests from four projects that Undertow had not run on, wrote down what each one changes for a caller, and committed the list in [`1889ae3`](https://github.com/alpercandemir/undertow/commit/1889ae3a9006a0332e25b3a12d0a52618b2e4ecb) before the first run. It has not changed since. [Labels and rules](heldout-2.json) · [Recorded reports](results/try-heldout-2.json) · [Runner](try_benchmark.py)

| Project | Changes shown | Controls with a report | Time per pull request |
| --- | ---: | ---: | ---: |
| tomlkit | 4 / 4 | 0 / 2 | 20 to 24 s |
| jsonschema | 3 / 6 | 1 / 2 | 31 to 50 s |
| astroid | 2 / 4 | 2 / 2 | 284 to 557 s |
| arrow | 1 / 5 | 0 / 2 | 49 to 87 s |
| **Total** | **10 / 19** | **3 / 8** | **20 to 557 s** |

Controls are pull requests without a behavior change. All 24 comparisons ran. The run used Python 3.12.13 on macOS on 22 December 2026, with up to twelve pull requests at the same time. One at a time should be faster.

## False reports

By our rule, a false report is a finding on a control, or one that the pull request did not cause. There were 20 among the 89 findings.

**19 come from results whose order changes by itself.** astroid collects some results in a set of objects, and Python orders such a set by memory address. The same commit returns the same two values in either order. We confirmed that without Undertow, with plain Python on a single commit. Undertow repeats every difference once and drops it if it varies. With only two possible orders, some differences repeat by chance. This affected both astroid controls and three of its four other pull requests.

**One comes from an edited test.** jsonschema #1416 moves an import, and its test now replaces a function in another place. On the old code the replacement has no effect, so the call fails there. We expected this report and wrote that down before the run.

0.10.0 has the same problem. It gave 23 findings of the first kind on these pull requests, also in two jsonschema ones. Which ones appear changes from run to run. We [fixed this later](#what-we-fixed-afterwards).

## What it showed

| Pull request | Shown | Finding |
| --- | ---: | --- |
| tomlkit #736 | 1 / 1 | A second entry in an inline table gets a space after the comma. |
| tomlkit #748 | 1 / 1 | `dumps` with sorted keys no longer joins two keys on one line. |
| tomlkit #744 | 1 / 1 | A vertical tab after a number raises `InvalidNumberError`. |
| tomlkit #738 | 1 / 1 | The space after a date in an array survives. |
| jsonschema #1300 | 2 / 3 | `best_match` picks the shallower error, or the `anyOf` error itself. |
| jsonschema #1390 | 1 / 1 | `json_path` quotes names such as `1`. |
| astroid #3547 | 1 / 1 | A dictionary with an unknown value is inferred as a dictionary. |
| astroid #3557 | 1 / 1 | `package.Base` is no longer taken for the module `package.base`. |
| arrow #1234 | 1 / 1 | Afrikaans has a text for one week. The finding shows an internal function, where the old error is `KeyError`. |

Another 11 findings show real effects that our list does not name as separate changes.

## What it missed

We ran the test for each missed change again and read what Undertow recorded.

| Pull request | Missed | Reason |
| --- | ---: | --- |
| arrow #1264, #1242 | 2 | No test makes the call. The project's tests ask for 4,552 such texts, and all are the same on both versions. |
| arrow #1222 | 1 | **The old function does not accept the new argument.** Python rejects the call before the function starts, so Undertow records nothing on the old side. |
| arrow #1222 | 1 | No test makes the call. |
| jsonschema #1482 | 1 | No test makes the call. The pull request describes itself as a speed-up only. |
| jsonschema #1388 | 1 | The old version skips the tests for this format. The report does show that the list of known formats grew. |
| jsonschema #1300 | 1 | **The description hides the difference.** Both errors print as `37 was expected`. Only their positions differ. |
| astroid #3465 | 1 | **The description hides the difference.** The old result 1 and the new result 0 both print as `<Const.int l.0>`. The report shows another effect of the same fix. |
| astroid #3448 | 1 | The new test checks that a module is not imported. The call in it returns the same location on both versions. |

## What we fixed afterwards

**The measured version was slow in some projects.** astroid took 284 to 557 seconds, against 141 to 205 with 0.10.0. Watching for picked ports starts with the first socket that a program opens, and urllib3 opens one when it is imported. From then on, the watching itself took more time than the tests. With the fix in [`41e08ac`](https://github.com/alpercandemir/undertow/commit/41e08ac4f26c61b8fb6846216087dfb4d97381ab), astroid takes 165 to 217 seconds. We ran all 24 pull requests again. The same 10 changes and the same three controls appear.

**Undertow no longer reports an order that changes by itself.** It repeats such results more often and gives new objects other places in memory each time. [How it works](../docs/architecture.md#observed-calls). We ran the 20 pull requests without a behavior change from this evaluation, the [first one](heldout.md) and [Click and HTTPX](try.md) again, and both astroid ones twice. Only the expected report on jsonschema #1416 is left. The numbers above stay as they are, because these pull requests are no longer unseen.

The report that comes from an edited test and the missed changes are not fixed.

## The earlier pull requests

With that fix, we also ran the 44 pull requests of the [first evaluation](heldout.md) and of [Click and HTTPX](try.md) again. This checks that the two changes do what they should. It is not a fair number.

- **First evaluation: 14 of 20, after 9 of 20 with 0.10.0.** Requests #7505, #7502 and #7433 now show their change, and packaging #1611 shows two of its three. The six packaging findings with `<generator object>` on one side are gone. [Reports](results/try-heldout-after-0.10.0.json)
- **Click and HTTPX: 14 of 18, as before.**
- **None of the 12 controls has a report.**

## Limits of this result

- An AI assistant that also works on Undertow chose the projects, wrote the labels and scored the reports. No maintainer of these projects checked them. Every labelled input was run directly on both commits, without Undertow, before the labels were frozen.
- Three labels are close calls. A stricter reader could reject arrow #1234 and count 9. A more generous one could accept astroid #3465 and jsonschema #1388 and count 12.
- **Undertow could not run on two of the projects we chose first.** urllib3 and humanize create a `_version.py` when they are built and do not commit it. Undertow compares clean copies of the commits, so their code cannot be imported. It says so and exits with an error. jsonschema and arrow were the reserves and replaced them before the first run. Undertow has since learned to [use the generated file](../docs/architecture.md#generated-version-files). The results on this page are unchanged.
- We skipped astroid #3543, which changes results only on Python 3.13.
- Nineteen labels are too few to predict the rate for your project. Two of them, arrow #1264 and #1242, are the same change in opposite directions.
- Some tests fail on both versions and can hide a change: a tomlkit file that needs a Git submodule, one time-zone test in both arrow controls, and two tests in astroid #3448 and #3557. Those two rely on an import in another test file. Undertow also runs edited test files on their own, and there the import is missing.

These pull requests are no longer unseen. A later version that improves on them needs new ones for a fair number.

## Repeat it

Run this from the Undertow root. Each project needs its own Python 3.12 environment, in a folder with the project's name, that contains the project and its test dependencies. jsonschema also needs its `format-nongpl` extra.

```sh
for name in python-poetry/tomlkit pylint-dev/astroid python-jsonschema/jsonschema arrow-py/arrow; do
  git clone --bare "https://github.com/$name.git" ".undertow/eval-repos/$name.git"
done

python evaluation/try_benchmark.py --cases evaluation/heldout-2.json --repos .undertow/eval-repos \
  --environments path/to/environments --jobs 3 --output try-heldout-2.json
```

Use a Python that has Undertow installed at [`fd9ed28`](https://github.com/alpercandemir/undertow/commit/fd9ed28f9bb956989d2504cf4a9205bb92f69885), the measured version.
