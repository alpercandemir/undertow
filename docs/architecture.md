# Architecture and decisions

Undertow compares caller-visible behavior at two committed revisions. The engine establishes what changed. A reviewer decides which behavior belongs in a test.

```mermaid
flowchart TD
    plan["Order cases and prepare each commit"] --> replay["Repeat batches on base and head"]
    replay --> confirm["Run differing inputs alone"]
    confirm --> review["Report findings and gaps"]
    review -->|GitHub| comment["Reconcile one advisory comment"]
    review -->|Local| choice["Reviewer keeps old or new behavior"]
    choice --> verify["Save one test verified on both commits"]
```

## Components and entry points

The Python [coordinator](../src/undertow/coordinator.py) owns replay order, time limits, isolation and proof checks. Adapters own language and runtime behavior. Keeping the coordinator, official adapters, schemas and contract tests together lets a change to the protocol be tested against every implementation.

| Entry point | Responsibility |
| --- | --- |
| [Pull request workflow](examples/undertow-try.yml) | Install the project and run the local trial on [the base and the merge result](#pull-requests). |
| [Scenario review](../.github/workflows/review.yml) | Build a [plan](../src/undertow/planning.py), prepare the revisions, execute the cases and hand evidence to a separate publisher. |
| [Local trial](../src/undertow/trial.py) | Run the project's own Python tests on both commits and [compare what they received](#observed-calls). |
| [Kept test](../src/undertow/keep.py) | Write one observed difference as an ordinary test and [check it on both commits](#kept-tests). |
| [Local CLI](../src/undertow/cli.py) | Suggest editable scenarios, check the environment, compare commits and export a verified test locally. |
| [Checkout scripts](../actions/behavior-replay/) | Exercise adapters and reproduce earlier reports from a source checkout. |

The [scenario caller](examples/undertow-pr.yml) pins the reusable workflow to an exact commit. Scenario review ends with evidence. The [legacy callee](../.github/workflows/undertow.yml) retains its earlier contract for installed callers.

## Adapter protocol

Each operation exchanges one request file and one response file. Files keep project output separate from protocol messages. The [protocol](../src/undertow/protocol.py) validates the [v1 schema](../protocol/v1.schema.json), request identity, ordered outcomes and advertised capabilities. A worker may support execution alone. Discovery, generation and verification are independent capabilities. Protocol, project configuration and saved report formats have independent versions so old evidence remains readable.

Three choices shape the [Python](behavior-replay.md), [JavaScript](javascript-replay.md), [command](command-replay.md) and [HTTP](http-replay.md) adapters.

- Native tests use Node's built-in runner, so an exported test adds no dependency. A clean TypeScript build prevents stale JavaScript from hiding a change.
- Command replay compares exit status and output, which covers every other toolchain without a new adapter.
- HTTP replay passes an open socket to the service instead of a port number. This avoids a race between choosing a port and binding it.

See the [adapter contract](adapters.md) for wire examples and compatibility tests.

## Revision environments

Actions takes reviewed configuration and probes from the target tip. It compares the unique merge base with the exact PR head, excluding unrelated target changes and synthetic merge commits. Discovery parses committed declarations before executing project code. Explicit [scenarios](../schema/undertow-v1.schema.json) run first. Equivalent calls run once and retain both origins.

[Preparation](../src/undertow/preparation.py) reads each commit's manifests separately so changes to dependencies participate in the comparison. The target can select a project root. Separate package trees, installer state and caches limit cross-contamination. The two revisions still share a runner and account. Use [trusted inputs and code](../SECURITY.md) throughout.

## Confirming a difference

Repeated batches establish stability on each side. A differing case must also reproduce alone on both sides. This rejects differences that depend on an earlier case. Compare typed values, including exception identities. A setup failure cannot stand in for an application exception.

The guide defines each [status](behavior-replay.md#read-the-result) and how [coverage](behavior-replay.md#coverage) is counted. An empty Actions plan is skipped, and zero attempts give unknown coverage.

### A change the existing tests missed

When both units are reserved, the [original feed](../evaluation/replay-examples/stock-feed/source/stock_feed.py) returns `0`. A [refactor](../evaluation/replay-examples/stock-feed/candidate.patch) returns `False`. Python considers the two equal, but the [listing probe](../evaluation/replay-examples/stock-feed/probe.py) shows “Check availability” in place of “Sold out”. This is why the comparison preserves value types.

## Observed calls

`undertow try` takes no input. Generated inputs reached none of the 20 [historical pull requests](../evaluation/try.md), and asking for a probe moves the work to the person who wanted help. A project's tests already call its code with realistic values, so Undertow observes those calls.

- **What counts as a call.** The [recorder](../src/undertow/python/recorder.py) runs beside pytest and watches calls that enter project code from outside it. Calls between project functions are internal and stay out of the report. It uses `sys.monitoring`, which needs Python 3.12 or later.
- **Which tests run.** The old commit's tests run against both versions of the code, so a change cannot hide a difference by editing or deleting a test. Test files that the change adds or edits then run against both versions too.
- **How uncommitted work is compared.** Agents edit files before anyone commits, so without `--against` or `--head` the working tree is the candidate. [Undertow](../src/undertow/git.py) builds a temporary commit on top of `HEAD` through a separate index file. The report keeps an exact commit identity, and the user's files, index, stash and refs do not change. The same work on the same commit gets the same ID. No ref points to it, so Git removes it in a later cleanup. Ignored files stay out, even if staged by force. So do `.undertow/`, bytecode and virtual environments, because they are not part of a change. Explicit refs mean committed sources only, which keeps recorded runs reproducible.
- **When two calls match.** They come from the same test, reach the same function in the same order and have the same arguments. Default values are left out, so adding an optional parameter still matches. If a function moved to another file, the call matches when the test reaches one new function with the same name there.
- **Calls from several threads.** Which thread runs first can differ between two runs. When a client and a server in one test call the same function, a single order would compare the client's results with the server's. The recorder therefore separates the calls of the main thread from those of each function that other threads run. Numbering the threads instead was worse. In a pool, chance decides which worker gets a call, so in our example with real changes Undertow found some of them in only 2 of 40 runs instead of 40. Threads of a pool can also overtake each other. Outside the main thread, Undertow therefore first matches calls with equal inputs, whatever their order. If a change renames the function that a thread runs, the calls still match when it is the only one that is new.
- **Calls that cannot be fully compared.** "No difference" must not cover calls that nobody compared, so the output lists them under their own heading with the reason. There are four. The input looks different, for example because a model got a new field. The new version no longer makes the call. The result is too large to read to its end, and the part that was read is equal. Or one test calls the same function more than 400 times, and the recorder keeps the first 400 for each kind of thread. For a changed input, the output shows both inputs with their results. This is not a finding, because a different input may explain a different result. Undertow repeats these tests too, so calls with random inputs count as varied and stay off the list. Calls of a test that fails on either version are not listed, because the output names tests that stop. A new test that fails on the old code is the exception. That is normal for a test of new behavior, so nothing is said about its calls.
- **What is compared.** Returned and yielded values, and exception class names. Values are compared as text that keeps `0` and `False` apart. Objects use their own `repr`, or their public attributes without one. Changes that show in neither are missed.
- **Long values.** A report keeps the first 20,000 characters of a value, which is also the limit for everything a generator yields. The recorder reads up to 10,000 items of a list or dictionary and 20 levels of nesting. Objects without a `repr` often refer to each other, so for them the limits are 400 objects and 6 levels. If two values are equal up to a limit, the call is listed as not fully compared. The recorder reads a large `str`, `bytes` or `bytearray` only as far as this text needs. Writing it in full could take four times its memory and break a project's test that limits memory. The kept text is the same as if the whole value had been written. Paths become short labels, so a value full of paths is read further. A subclass can have its own `repr`, so subclasses and other objects are still written in full first.
- **Returned generators.** Some functions return a generator instead of yielding themselves. The caller then receives an object, but what matters to it are the values. The recorder notes each value when the caller reads it, and never reads the generator itself, because that would take the values away and run code earlier than the project does. A generator that nobody reads has no result to compare. Other lazy objects, such as `map` or an iterator class, are still described as objects.
- **Ports.** A test server usually asks the system for any free port, so its address differs on every run and no call that contains it would match. The recorder learns which ports the system picked and writes them as `<port>`. A port that the project chose itself stays visible, so a changed default is still a difference. A list of typical port numbers could not tell the two apart. The recorder watches the request for a free port with an audit hook and does not replace anything in the project's process. Python calls such a hook for very many events and cannot remove it, so the recorder adds it only when a test creates its first socket. It also avoids the lookups that raise these events, because they once doubled the time for a large suite. It cannot see ports that are picked in another process, so those calls still do not match. An ordinary number that happens to equal a picked port is also written as `<port>`. This can hide a difference but not invent one, because the repeated run gets other ports.
- **When a difference counts.** The affected tests run again in fresh processes on both commits. A call that varies is counted and left out. If more than 300 tests are affected, or only one version has a test, Undertow repeats the whole file. One repetition is not enough when only the order differs. Python orders a set of objects by memory address, so two objects have only two orders, and the same difference can appear twice by chance. The [second evaluation](../evaluation/heldout-2.md#false-reports) found 19 such findings. Undertow repeats these results up to five more times and stops as soon as none is left. A stable change of order, such as a reversed sort, repeats every time and is reported. Differences in calls outside the main thread are repeated in the same way, because threads that share a queue or a counter can also take the same values twice by chance.
- **Why repeated runs move objects.** More runs alone were not enough, because a program that does the same work often gets the same addresses. One call in an astroid pull request without a behavior change repeated its difference in 37 of 48 runs. On Python 3.13 and 3.14, a small example had one fixed order on each commit, and an unrelated edit could change it. No number of runs would show that this order means nothing. In repeated runs, the recorder therefore takes and frees small blocks of memory in random order before each project module, test and recorded call. New objects then land in other places, and a result that does not depend on addresses stays the same. This takes less than 1 MB, so tests that limit their memory still pass. No astroid call repeated its difference in more than 16 of 48 runs after that. For this pull request we expect 0.003 false findings of this kind per comparison, against 0.4 with more runs alone.
- **What we did not do about order.** Ignoring order would hide real changes. So would leaving out every change of order in a function whose order varied once, because its other results can be stable. A different hash seed for each run would also shuffle sets of text, but then nobody would see that someone added a sort to one.
- **What remains.** If a result is a single item picked from such a set, Undertow repeats it only once, so a difference can still appear by chance. The same is true for a result in the main thread that depends on how fast another thread is. A set of classes can keep one order per commit, because classes are too large for the blocks that the recorder moves. If someone sorts a result whose order changed by itself, Undertow counts it as varied, because the old result does not repeat.

The report puts changes that no test noticed first. It also names changed functions that no test reached, existing tests that stopped passing, and tests that fail on both commits. Without the last list, a missing dependency could stop most tests and still look like agreement. A `conftest.py` that cannot be imported, or another problem that stops pytest before it collects a test, is listed in the same way. No difference means only that these calls agree.

This path does not use the adapter protocol. A finding can become an ordinary test, as described under [kept tests](#kept-tests).

### Generated version files

hatch-vcs and setuptools-scm write a Python file with the version, often `_version.py`, when they build a project. Git usually ignores it. A clean copy of a commit then lacks a file that the project imports, and no test can run. Undertow [copies this file](../src/undertow/python/version_file.py) from the working tree into both versions.

- **It cannot cause a difference.** Both versions get the same bytes. If one commit contains a different file at that path, nothing is copied and the failed import is reported. The copy may name an older version, but it does so on both sides.
- **The commits keep their identity.** The report names the exact commits and lists the added file under `version_files`. The output names it too.
- **Only declared files are copied.** Ignored files often hold credentials. Undertow copies a file only if `pyproject.toml` names it as `version-file` for hatch-vcs, or as `version_file` or `write_to` for setuptools-scm. It must be a Python file inside the project that is not reached through a symbolic link. The report holds its path, not its content.
- **Why from the working tree.** An ordinary local install writes the file there, editable or not. An installed package has other paths and can come from another release.
- **Why not build each commit.** A build runs more code, may need the network and gives each commit its own version. Every result that contains the version would then differ.

When the file does not exist yet, the output asks the user to install the project. Declarations in `setup.py` or `hatch.toml`, other generated code and `undertow review` are not covered.

### Inputs close to observed calls

Tests often miss the exact value where a condition changes. If `amount >= 100` becomes `amount > 100` and no test uses 100, the observed calls agree. For some changed functions, Undertow therefore [varies recorded arguments](../src/undertow/python/nearby.py) and compares both commits again. The danger is calling something that sends, deletes or charges, so two independent barriers decide what runs.

- **A static check.** It has a list of allowed syntax, builtins and methods. Anything else makes the function unsure, and an unsure function is skipped. It must be a top-level function without a decorator. It may use constants, helpers in the same file that pass the same check, and containers it created itself. Imports, attributes, methods of the project, global writes and changes to an argument are all refused.
- **Execution without the project.** Undertow copies the approved source into a fresh process. No project module is imported and only the allowed builtins exist. Arguments are rebuilt from literals, so a client or an open file can never be one. The process may run for ten seconds.

The copy must first repeat every recorded result it is given, on both commits. This catches code that a test patched. New inputs change one number or string at a time: plus or minus 1, or a constant from either version of the code. Constants above ten million are left out because they could exhaust memory. A difference must repeat in a new process. Undertow uses up to 20 recorded calls and 200 new inputs per function, and skips functions whose observed calls already differ.

We chose the strict check over wider reach. [On the historical pull requests](../evaluation/try.md#inputs-close-to-the-tests) it accepts 1 of 32 changed functions, so it helps with standalone calculations and rarely with classes. The report names every changed function it skipped and why.

### Pull requests

The [pull request workflow](examples/undertow-try.yml) runs `undertow try` and prints its output in the job summary. It replaces the automatic discovery of the [scenario review](scenario-review.md) as our recommendation for Python.

| | `undertow try` workflow | Automatic discovery |
| --- | --- | --- |
| Known changes shown, [tuned set](../evaluation/try.md) | 14 of 18 | 0 of 18 |
| Known changes shown, [independent set](../evaluation/heldout.md) | 8 of 20 | 0 of 20 |
| Known changes shown, [second independent set](../evaluation/heldout-2.md) | 10 of 19 | Not measured |
| Pull requests without a change but with a report, both independent sets | 3 of 16 | 0 of 8 in the first |
| Permissions | Contents read | Contents and Actions read, pull requests write |
| Pull requests from forks | Yes | No |
| What a project copies | One file that does the work | A caller for a pinned 200-line workflow and a publisher |

- **Why not both.** Two checks that answer the same question make a reader wonder which one to believe. Discovery varies inputs for typed top-level functions, and most of the changes we studied are in methods. `undertow try` already [varies inputs](#inputs-close-to-observed-calls) where that is safe.
- **What stays.** The scenario review is still the only way to compare JavaScript, TypeScript, commands, HTTP services and hand-written inputs on a pull request. It stays as it is for those. Removing its Python discovery is a separate step, because `undertow init` shares code with it.
- **Base and merge result.** GitHub's default checkout is the pull request merged into its base, and the first parent of that commit is the base. Two commits of history are enough, and the workflow needs no value from the event.
- **A failed check means no comparison.** `undertow try` exits 0 with or without differences and 1 when it could not compare. The workflow passes that on. The last step always runs, so a failed installation is as visible as a failed comparison.
- **Installation is a guess.** The workflow tries the common ways to declare test dependencies. When the guess is wrong, the check fails if nothing ran, and otherwise lists the tests that fail on both versions with the reason. A project can then edit that one step, which is easier to read than a setting would be.

### Kept tests

`undertow keep` turns a finding into a check that the next change inherits. The reviewer decides only which side to keep. Everything else is derived from the report and the project.

- **Drafting is separate from checking.** The [draft](../src/undertow/python/draft.py) reads recorded text and source code and runs nothing. It refuses whatever has no short form as code. We prefer a refusal to a test full of setup that nobody would write by hand. The report does not record how an object was built, so methods are refused.
- **What counts as proof.** The [command](../src/undertow/keep.py) runs the draft under the same recorder as `undertow try`, on the exact commits of the saved report. The chosen commit must pass and repeat the recorded result. The other must fail during the test itself, after its single call gave the other recorded result. A failed import, fixture or teardown is not proof.
- **Ordinary collection.** pytest receives the folder, not the file. A name that the project's settings would ignore is therefore refused instead of saved as a test that never runs.
- **Type distinctions.** `==` cannot tell `0` from `False`. A type check is added only when the two recorded results are equal in Python, or when the other one is an object that might be. Otherwise the test stays as short as a person would write it, and it would accept a later change from `0` to `False`.
- **Imports.** The name is imported as the test that made the call imports it, because Undertow's own search path could hide an import that fails in the project.
- **Several findings.** `undertow try` stores the printed numbers in its report. `keep` always reads the latest report, so a number refers to the output the user saw last.

The test carries no Undertow comment or dependency, because the project owns it from then on.

## Evidence and identity

A [review receipt](../src/undertow/evidence.py) binds the report to the exact commits, scenario and effective settings. An export must match the saved review. Checksums detect inconsistency but cannot authenticate a complete replacement.

The Actions plan records target order, input identities, origins, exclusions, environments and group receipts separately from report versions. Omitting an argument differs from passing `null`. Nested property order in native arguments and HTTP JSON payloads participates in identity because a caller can observe it. Use full finding IDs for validation. A filename prefix is for readability only.

## PR feedback

The [publisher](../src/undertow/publisher.py) runs on a fresh runner without project execution. It checks the repository, workflow, run attempt, PR and current commit pair before accepting a bounded archive. It uses publisher job records to establish ownership of the comment and its contents. A copied marker is insufficient. Missing or conflicting evidence requires inspection.

One comment keeps the latest actionable result visible. A clean comparison can clear it. The final head read and comment update cannot be atomic, so the comment shows the head and links to the run. Publication failure leaves the comparison intact. Real fork exclusion remains unverified. Keep the internal-PR guards and local tests in place and validate a real fork separately after release.

## Verified export

`undertow export` turns one finding of a configured scenario into a test. The adapter generates the test from the saved evidence, and the coordinator checks the same bytes in a fresh copy of each commit. The chosen commit must pass. The other must fail at the generated assertion with the recorded typed observation. Unrelated failures, skips and changed test files save nothing. Python tests run with pytest and native tests with the built-in Node runner.

## Deadlines

The [budget](../src/undertow/budget.py) spans discovery, preparation and execution. The first job has ten minutes, with 480 seconds for internal work. Planning and each replay get up to 45 seconds, shared preparation 180, batches and confirmations eight each, and verification calls 30 each. All limits respect the remaining budget.

The publisher gets four minutes. Before checkout it reads the first job's start from GitHub. Missing, ambiguous, future or stale starts (660 seconds or more) stop the handoff. API work ends at the earlier of 840 seconds from the first start and 210 seconds from the second clock step. The final minute is reserved for reconciliation.

A local checkpoint records remaining cases. Cancellation can lose it. A controlled stop preserves valid observations and accounts for unfinished work explicitly. Timed-out and incomplete evidence cannot support a saved test. These limits cannot guarantee runner scheduling or the completion time of a submitted request.

## What we removed

`undertow try` is the main product, so code that it does not need has to earn its place. The tag [`evaluation-archive-2026-12-22`](https://github.com/alpercandemir/undertow/tree/evaluation-archive-2026-12-22) holds the last commit with all of these parts.

- **Committing tests from a pull request.** A reviewer could paste a finding reference into a manual workflow, and an isolated job then committed one test to the PR branch. It needed write access to the repository and more code than the comparison it served. `undertow keep` saves a test locally, where its author can read it before committing. A comment left by a caller that had this workflow can still be updated.
- **The v0.5 source review engine and the replay comment Action.** Nothing in the current product called them.
- **Earlier evaluation evidence.** It supports past decisions, not current use. Only the evaluation of `undertow try` stays in the tree.
- **Repeated documentation.** Statuses, coverage, settings, limits and security rules were explained in several guides. Each now has one home, and the other guides link to it.

Installed callers pin exact commits, so removing a file here changes nothing for them.
