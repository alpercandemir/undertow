# Undertow for engineering teams

**Team workflow.** A maintainer adds the versioned caller. Authors open PRs as usual. Reviewers inspect the [check and comment](pull-requests.md#planned-pr-feedback). With the [current preview](pull-requests.md#set-up-once) a repository writer can [select one behavior](pull-requests.md#select-one-finding) and commit one verified test to the PR branch. Keep `skip` for no change. Cases specific to your business can supplement discovery.

**Current example.** Follow the [one-file setup](pull-requests.md#set-up-once). [Automatic comparison](pull-requests.md#automatic-cases) needs no root scenario. The payment team can add one to exercise more amounts. The [hosted comparison](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491023089#summary-152357450106) shows the earlier download flow. The runner [prepares each revision](pull-requests.md#project-dependencies) from its committed manifests. Review version changes alongside the two observations. Automated comparison alone never generates a test.

Pick one question a caller would ask about a pull request. Will a shopper still see “Sold out” when the last unit is reserved? Will a payment of exactly 100 still qualify for a fee waiver?

[Set up the current GitHub Actions job](pull-requests.md#set-up-once) once. On every trusted internal PR the job runs the planned inputs on both commits. A **finding** means the difference was stable and repeated with that input alone. Reviewers decide whether it is a bug, a fix or an intentional change to the contract.

[Review a payment change](#review-a-payment-change) · [Supported projects](#supported-projects) · [Plan a pilot](#try-it-with-one-team)

## What passing tests can miss

In the [stock example](architecture.md#a-change-the-existing-tests-missed), the shop has two units and both are reserved. A refactor changes the type of the available quantity. All four existing tests pass on both commits.

```mermaid
flowchart TD
    accTitle: The effect of changing a stock count from zero to false
    accDescr: With both units reserved, numeric zero displays Sold out. Boolean false displays Check availability.
    order["Two units in stock, two reserved"] --> base["Base returns the number 0"]
    order --> head["Head returns the boolean false"]
    base --> sold["Listing shows Sold out"]
    head --> check["Listing shows Check availability"]
    sold --> review["Should the feed always return a number?"]
    check --> review
```

Python considers `False == 0` true. The [listing test](../evaluation/replay-examples/stock-feed/source/existing_tests.py) also supplies its own numeric response. The [probe](../evaluation/replay-examples/stock-feed/probe.py) connects the real feed to the listing and records both outputs. This gives the reviewer a concrete reason to preserve the number.

## Review a payment change

Suppose a PR simplifies a fee calculation. The published rule waives the fee for payments **of 100 or more**. The reviewer wants to know whether the threshold moved.

The [sample PR](https://github.com/alpercandemir/undertow-showcase/pull/9) changes `calculate_fee(amount)` in `payment.py` from `return 0 if amount >= 100 else 5` to `return 5 if amount <= 100 else 0`. Both existing tests passed.

### Choose the cases together

The author and a QA engineer can start with one input on each side of the threshold and one exactly on it. Include other values that matter to callers. A probe describes what to call and what to observe. It can leave the expected result open.

Save this as `undertow.yml` in the project root.

```yaml
version: 1
name: payment-fees
python:
  probe: ./undertow_probe.py
  modules: [payment]
max_findings: 6
```

Save the probe beside it as `undertow_probe.py`.

```python
from payment import calculate_fee

CASES = {
    "Zero amount": 0,
    "Small payment": 1,
    "Below threshold": 99,
    "At threshold": 100,
    "Above threshold": 101,
    "Large payment": 10000,
}


def probe(amount):
    return calculate_fee(amount)
```

Merge both files into the target branch and [connect the workflow](pull-requests.md#set-up-once). The probe calls the same function on both commits and returns the fee.

### Compare the branch

Open the PR and read the Actions summary. All six inputs are comparable. Five match. One differs.

```text
Case: At threshold
Input: probe(100)
base: {"returned": 0}
head: {"returned": 5}
```

### Decide what to do

```mermaid
flowchart TD
    accTitle: Review each planned case after CI passes
    accDescr: Investigate missing results, record matches and ask which behavior to preserve for each finding. Consult the API owner if the contract is unclear.
    run["Open or update the PR"] --> results["Check each planned case"]
    results -->|Missing comparison| gap["Investigate the gap"]
    results -->|Unchanged| record["Record what matched"]
    results -->|Finding| contract{"Which behavior<br/>should callers expect?"}
    contract -->|Base| fix["Request a fix"]
    contract -->|Head| accept["Document the change"]
    contract -->|Undecided| ask["Ask the API owner"]
```

Read the status **and** the planned, attempted and comparable counts in the Actions summary. A finding can coexist with missing comparisons.

| Status | Review action |
| --- | --- |
| `observed_difference` | Inspect the input and both outcomes. Check which callers depend on the old result. |
| `no_observed_difference` | State which cases matched. Other inputs may still behave differently. |
| `unavailable` | Leave the question open. Check the case reasons, dependencies and [troubleshooting steps](installation.md#troubleshooting). |

Python normally stops at the first confirmed difference. The stock example can show **4 of 4 attempted cases comparable** with **6 planned**. Two cases remain unevaluated. The fee example sets `max_findings` to six so the limit cannot cut the comparison short. See [coverage](behavior-replay.md#coverage).

### Keep a regression test

The fee waiver includes 100. Select `base` in the [Actions form](pull-requests.md#choose-a-test) for this finding to commit a test. The test passes on base and fails on head at the assertion with the recorded fee of 5. Inspect the test and its proof. If the change was intentional instead, the `head` option protects the new rule. You can also leave the decision open.

Here is how a reviewer could explain the decision on the PR.

> Payments of 100 now incur a fee of 5. We compared all six cases, and the other five matched, including 99 and 101. Our rule includes 100, so please restore the waiver in a separate commit after the test lands.

### Check the fix

Check the exact test commit in project CI. In the [hosted exercise](plans/21-test-commit.md#hosted-acceptance),
both PR workflows required approval, so the reviewer ran only the project's
payment suite. The new test expected 0 and observed 5. Both earlier tests
passed. After a separate author fix, all three passed. Only the new test
differed from the target, so automatic discovery found no eligible change.

For the configured six-case scenario above, restore the waiver in a separate
commit and check the new head. Expect all six reviewed cases to match.

<a id="choose-a-workflow"></a>

## Supported projects

Each current configuration describes one scenario. Choose the interface your callers use.

| What the team maintains | What to compare | What you can keep |
| --- | --- | --- |
| [Python library](behavior-replay.md) | A probe's return value or the name of an exception class | Verified pytest file |
| [JavaScript or TypeScript SDK](javascript-replay.md) | An exported function called with no options, an empty object and `null` | Verified `node:test` file |
| [Command-line tool](command-replay.md) | Exit status, stdout and stderr for each named input | Report for a project-specific test |
| [Local HTTP service](http-replay.md) | Status and selected response fields across ordered requests | Report for an integration test |

### Check API compatibility

Vary one detail a client controls. In the [HTTPX review](examples/httpx.md), 1,425 tests passed on both commits with external network tests excluded. When building a request for `/?a=1`, passing `params=None` preserved the query on both sides. Passing `params={}` changed the result from `/?a=1` to `/`. The reviewer chose to preserve the new behavior. The [verification record](../evaluation/results/httpx-query-params/verification.json) shows the test failing on base and passing on head.

For an HTTP service, check the response field that a client reads. In the [order example](../examples/http-replay/undertow.yml), both versions return 201 but `discount` changes from `0` to `null`. Ignore the generated request ID and keep the discount in the comparison. The local service must [accept an inherited listening socket](http-replay.md#service-lifetime-and-evidence).

### Review a refactor

Pair the boundary case with controls. In the [shipping command](command-replay.md#try-the-example), changing `>= 50` to `> 50` leaves 49 and 51 unchanged. Only 50 moves from free to paid. If the policy still includes 50, request a fix and add an assertion for that quote in the project's command tests.

### Confirm a bug fix

Turn the reported failure into a small, synthetic example. In the [credit allocation example](../evaluation/replay-examples/credit-split/probe.py), the customer should receive all 1,000 cents even when a credit is split three ways.

```mermaid
flowchart TD
    accTitle: A fix that gives the customer the full credit
    accDescr: The base pays 999 cents. Head gives the remaining cent to the first group. The reviewer keeps head and the test fails on base.
    input["Split 1,000 cents across three equal groups"] --> before["Base pays 333 + 333 + 333"]
    input --> after["Head pays 334 + 333 + 333"]
    before --> total["Compare totals of 999 and 1,000 cents"]
    after --> total
    total --> choose["Reviewer chooses head"]
    choose --> proof["Test fails on base and passes on head"]
```

Read the [generated test](../evaluation/replay-examples/results/credit-split/regression.py) before adopting it. It checks both the total and which group gets the extra cent. Confirm that receipt order is part of the contract before committing to that detail.

### Review code written by an AI assistant

Choose the cases before delegating a change. For the fee refactor, keep the reviewed probe fixed and ask the assistant to simplify the calculation while preserving the waiver. Review the patch and any proposed changes to the probe separately.

```mermaid
sequenceDiagram
    accTitle: Review an assistant's refactor with agreed cases
    accDescr: The author inspects the patch and runs tests before replay. The reviewer checks both outcomes and coverage before deciding.
    participant Author
    participant Assistant
    participant Undertow
    participant Reviewer
    Author->>Assistant: Simplify the fee calculation
    Assistant-->>Author: Propose a patch
    Author->>Author: Inspect, commit and run tests
    Author->>Undertow: Open the pull request
    Undertow-->>Reviewer: Show both results and coverage
    Reviewer-->>Author: Request a fix or document the decision
```

GitHub Actions runs replay without model calls or API keys.

## How replay produces evidence

Only an explicit choice starts verification.

```mermaid
flowchart TD
    accTitle: How the coordinator compares snapshots
    accDescr: The coordinator uses one adapter for both revisions. All adapters produce evidence. Python, JavaScript and TypeScript also support verified tests.
    cli["PR and optional scenarios"] --> core["Python coordinator"]
    git["Base and head snapshots"] --> core
    core --> py["Python"]
    core --> js["JavaScript or TypeScript"]
    core --> cmd["Command"]
    core --> http["Local HTTP"]
    py --> compare["Compare repeats and confirm differences in isolation"]
    js --> compare
    cmd --> compare
    http --> compare
    compare --> report["Review report and coverage"]
    report -->|All adapters| evidence["Keep evidence"]
    report -->|Python or JS/TS finding| verify["Select a side and verify a test on both commits"]
```

The [coordinator](architecture.md#components-and-entry-points) handles Git snapshots, time limits and comparisons. Adapters run the selected scenario. By default, each side runs twice, with a fresh copy for each batch. A difference that disappears when the case runs alone stays unconfirmed.

The [workflow artifacts](pull-requests.md#choose-a-test) record both commits, the cases, the comparison and any verified tests. When a branch moves, use the new run for that commit.

## Try it with one team

Start with one API that changes often and a reviewer who knows its callers. Keep the check optional while the team measures its value. The [roadmap](roadmap.md#readiness-decision) leaves broader adoption open.

| Suggested timing | Who | What to do |
| --- | --- | --- |
| Week 1 | API owner and QA engineer | Choose the paths that qualify for review. Agree on a reusable scenario and record setup time. |
| Week 2 | PR authors and reviewers | Record the planned decision before opening the Actions summary for each qualifying PR. |
| Week 3 | Platform engineer | Check access, artifact contents and how reviewers handle gaps. |
| Week 4 | Engineering lead and reviewers | Compare decisions before and after replay. Review follow-up work, time spent and voluntary reuse. |

Keep one entry per qualifying PR, including missed and unavailable runs. Record the commit pair, coverage, planned action, final decision, link to a fix or test, minutes spent and who requested the run. Keep private details with your team.

At the end, ask which decisions changed and whether reviewers want to keep using the scenario. Teams joining Undertow's [external maintainer pilot](../evaluation/maintainer-replay-pilot.md) should follow its enrollment rules and review the next five qualifying PRs per project, even if that takes longer than four weeks.
