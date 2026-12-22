# Injected bugs

**When tests ran the code but checked nothing, `undertow try` showed 117 of the 170 bugs they let through. When a project's own careful tests let a bug through, it showed 7 of 47.**

So Undertow can stand in for a missing check. It cannot stand in for a missing test input, because it sees only what the tests see.

We put 400 small bugs into four real projects, one at a time, and ran each project's tests with Undertow. The [other](heldout.md) [evaluations](heldout-2.md) use real pull requests, where nearly every correct finding came from a test that the pull request itself added or edited. This one measures the promise that Undertow shows changes "even when the tests still pass".

[Recorded results](results/injected-bugs.json) · [Script](injected_bugs.py)

| Bugs shown | The project's tests fail | Its tests pass, the line ran | Weakened tests pass, the line ran | No test ran the line |
| --- | ---: | ---: | ---: | ---: |
| Click | 68 / 73 | 0 / 8 | 32 / 42 | 0 / 17 |
| sqlparse | 74 / 77 | 0 / 9 | 30 / 40 | 0 / 5 |
| boltons | 58 / 62 | 2 / 13 | 25 / 39 | 0 / 21 |
| structlog | 61 / 73 | 5 / 17 | 30 / 49 | 0 / 5 |
| **Total** | **261 / 285** | **7 / 47** | **117 / 170** | **0 / 48** |

"Shown" means a before and after that came back when the tests ran again. Click helped us improve Undertow. The other three are new to it. The two middle columns leave out 20 edits that change nothing a caller can see.

## What the numbers say

- **Missing checks.** Weakening the tests let 123 more bugs through. Undertow showed 110 of them.
- **Missing inputs.** Careful tests check almost everything they receive. A bug that gets past them usually needs an input that no test uses. Undertow then has nothing to compare.
- **Failing tests.** Here the tests already warn you. Undertow adds which result changed, in 261 of 285 cases.
- **Code that no test runs.** Undertow showed no difference for any of these 48 bugs.

## What it missed

**24 of the 285 bugs that made tests fail**

| Bugs | Reason |
| ---: | --- |
| 7 | Some or all of the project can no longer be imported, so its tests make no calls. |
| 5 | The effect is text written to a stream, a pager or a log. |
| 5 | The result varies on every run, for example because it contains the current time. |
| 3 | The program never ends. |
| 2 | The effect is a warning. |
| 1 | The effect is the result of `==`, which Undertow leaves out on purpose. |
| 1 | The changed function is a `lambda`, which Undertow does not record. |

**40 of the 47 bugs that the project's own tests let through.** Three change which line a warning names, one changes printed text, one changes the message of an exception, and one changes a result that varies on every run. For the other 34, Undertow recorded no stable difference. We had to write an input ourselves to see each of them.

## False report

**Undertow reported a difference in boltons that no bug caused.** One test runs a client and a server in two threads, and both call `read_ns`. Undertow matches calls by their order, and here the order depends on the threads. Comparing the clean commit with an identical copy gave the same report in 2 of 40 runs of that test file.

It was the only finding for two bugs. We count neither as shown. One of them is on a line that no test ran, so the script itself counts 1 of 48 there.

**We fixed this afterwards.** Undertow now separates the calls of each kind of thread. [How it works](../docs/architecture.md#observed-calls). How often the false report appears depends on timing. We compared identical code in that test 120 times, six at a time. Before the fix, 51 comparisons had a false report in one measurement and 16 in another. After it, none of 120 had. We also ran the 200 boltons and structlog bugs again. Both false reports are gone, and every other bug that was shown still is. The numbers above stay as measured. The script now also tells calls of different threads apart. This changes nothing for the version of Undertow that we measured.

**A second cause is not fixed.** structlog runs its tests in random order with `pytest-randomly`, and one test leaves a value behind that changes the result of another. We found this after the evaluation, when 1 of 60 comparisons of identical code had a false report.

## How it works

1. **Choose the bugs first.** The script lists every place in the project where it can swap a comparison, swap `and` and `or`, negate a condition, or change a number or a boolean. It skips annotations, `@overload` signatures and docstrings. A fixed random seed picks 100 of the 622 to 3,557 places in each project before anything runs.
2. **Record the clean commit twice.** Results that differ between the two runs are left out.
3. **Add one bug and compare.** The script calls the same code as `undertow try`, which repeats every difference. It records the clean commit once instead of once per bug. For nine Click bugs we also ran the real command, and it gave exactly the same number of findings.
4. **Do it again with weakened tests.** These make the same calls but accept any result. `assert f(1) == 2` becomes `f(1) == 2`. `self.assertEqual`, mock assertions and `pytest.raises` accept anything too.
5. **Check the bugs that passed by hand.** For each of the 67 bugs that the project's own tests let through, we looked for an input that gives a different result and ran it on both versions. 47 are real changes and 20 are not. Each verdict is in the results under `by_hand`.

## Limits

- **Weakened tests are kinder than real weak tests.** They still use the inputs that careful authors chose. A project with weak tests usually makes fewer calls, so expect less than 117 of 170.
- **Small edits are not real mistakes.** Many break the code more plainly than a person would.
- **All four projects have thorough tests and mostly return values.** The [first evaluation](heldout.md) shows how much worse it gets when results go to a stream.
- **An AI assistant that also works on Undertow** chose the projects, wrote the script and did the hand check. No maintainer has checked it. Two verdicts are close calls: `ReindentFilter` in sqlparse has defaults that the project itself never uses. We count both as real. Two edits in structlog matter only on Python 3.11 and count as no change.
- **"The line ran" means its statement ran.** Code that runs when a module is imported counts. Lines that run only in another process do not.
- **We ran the Click bugs once before, as a trial.** It stopped every run after 25 seconds, and seven of eight stopped runs were only slow, because hundreds of failing tests take pytest longer. The script now repeats a stopped run with 100 seconds. We changed nothing in Undertow.
- One hundred bugs per project give a rough number, not a precise rate.

## Repeat it

The run took 19 minutes with six comparisons at once, on Python 3.12.13 and macOS, on 22 December 2026. It measured Undertow at [`2d9a870`](https://github.com/alpercandemir/undertow/commit/2d9a870), which is newer than 0.10.0.

Run this from the Undertow root. Each project needs its own Python 3.12 environment, in a folder with the project's name, that contains the project and pytest 8.3.5. structlog also needs pytest-asyncio, pytest-randomly, simplejson and time-machine. The script names the exact commits.

```sh
for name in pallets/click andialbrecht/sqlparse mahmoud/boltons hynek/structlog; do
  git clone --bare "https://github.com/$name.git" ".undertow/eval-repos/$name.git"
done

python evaluation/injected_bugs.py --repos .undertow/eval-repos \
  --environments path/to/environments --output injected-bugs.json
```

Use a Python 3.12 that has Undertow installed. Add `--projects structlog --bugs 12` for a check that takes under a minute.
