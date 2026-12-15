# Undertow for engineering teams

After CI passes, pick one question a caller would ask about the pull request. Will a shopper still see “Sold out” when the last unit is reserved? Will a payment of exactly 100 still qualify for a fee waiver?

Undertow runs the same inputs on two Git commits. It reports a **finding** when each commit gives a stable result and the difference persists when the case runs alone. The reviewer decides whether the change is a bug, a fix or an intentional change to the contract.

```mermaid
flowchart LR
    accTitle: From caller inputs to a verified regression test
    accDescr: Run the same cases on both commits, reproduce differences, then decide which behavior to keep and test where supported.
    scenario["Pick inputs"] --> replay["Run both commits"]
    replay --> confirm["Confirm differences"]
    confirm --> decide["Choose a side"]
    decide --> test["Verify a test"]
```

[Try a PR review](#review-a-payment-change) · [Choose a workflow](#choose-a-workflow) · [Automatic PR check](pull-requests.md) · [Manual Action](#run-a-manual-github-actions-review) · [Plan a pilot](#try-it-with-one-team)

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

[Install the CLI with pytest](../README.md#install-the-cli) and activate its environment. Use trusted commits, reviewed scenarios and synthetic inputs in a [disposable environment without credentials](../SECURITY.md). Replay executes project code with your permissions. Temporary copies cannot prevent writes to external files or services.

### Create a practice branch

Run these commands in one shell to create a temporary Git repository. For your own PR, start at the project root with both revisions available locally, commit your changes and install the dependencies needed by both commits.

```sh
demo=$(mktemp -d)
git init -q -b main --template= "$demo/payments"
cd "$demo/payments"
git config user.name Demo
git config user.email demo@example.invalid
echo 'def calculate_fee(amount: int): return 0 if amount >= 100 else 5' > payment.py
git add payment.py
git commit -qm "Waive the fee from 100"
git switch -qc simplify-fees
echo 'def calculate_fee(amount: int): return 5 if amount <= 100 else 0' > payment.py
git commit -qam "Simplify the fee calculation"
```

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

For your own project, [`undertow init --against main`](installation.md#ask-for-a-suggestion) can suggest cases for a supported Python, JavaScript or TypeScript function. Review those suggestions and commit the configuration and any probe the team wants to reuse. Add `.undertow/` to `.gitignore` so reports stay local.

### Compare the branch

```sh
undertow doctor --against main
undertow review --against main --output .undertow/payment-review
cat .undertow/payment-review/summary.md
```

`doctor` checks prerequisites without running the project. `review` compares the merge base of `main` and `HEAD` (**base**) with the committed branch tip (**head**). It reads the same reviewed configuration and probe for both commits. A warning about uncommitted files is expected in this demo.

All six inputs are comparable. Five match. The CLI shows one finding.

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
    run["After CI, replay the PR"] --> results["Check each planned case"]
    results -->|Missing comparison| gap["Investigate the gap"]
    results -->|Unchanged| record["Record what matched"]
    results -->|Finding| contract{"Which behavior<br/>should callers expect?"}
    contract -->|Base| fix["Request a fix"]
    contract -->|Head| accept["Document the change"]
    contract -->|Undecided| ask["Ask the API owner"]
```

Read the status **and** the planned, attempted and comparable counts in `summary.md`. A finding can coexist with missing comparisons.

| Status | Review action |
| --- | --- |
| `observed_difference` | Inspect the input and both outcomes. Check which callers depend on the old result. |
| `no_observed_difference` | State which cases matched. Other inputs may still behave differently. |
| `unavailable` | Leave the question open. Check the case reasons, dependencies and [troubleshooting steps](installation.md#troubleshooting). |

Python normally stops at the first confirmed difference. The stock example can show **4 of 4 attempted cases comparable** with **6 planned**. Two cases remain unevaluated. The fee example sets `max_findings` to six so the limit cannot cut the comparison short. See [coverage](behavior-replay.md#coverage).

### Keep a regression test

The fee waiver includes 100, so choose `base` at the prompt. Export before changing the branch or the scenario.

```sh
undertow export --against main --evidence .undertow/payment-review \
  --expect ask --output .undertow/payment-test
```

| Choice | When to use it | Expected verification |
| --- | --- | --- |
| `base` | Callers still rely on the old behavior. | Base passes, head fails. |
| `head` | The new behavior implements the intended change. | Base fails, head passes. |
| `skip` | The team wants to keep only the report. | No test requested. |

For this PR, look for `base pass · head fail`. Undertow saves the verified test only if it passes on base and fails at the generated assertion on head with the recorded fee of 5. A missing module or unrelated failure cannot verify the test. Check `verification.json` and `test_undertow_regression.py` in `.undertow/payment-test/`. A [draft-only export](installation.md#keep-one-finding) skips verification.

Here is how a reviewer could explain the decision on the PR.

> Payments of 100 now incur a fee of 5. We compared all six cases, and the other five matched, including 99 and 101. Our rule includes 100, so please restore the waiver and add the verified test with the fix.

### Check the fix

Inspect the test before adopting it. In the **temporary payments repository only**, restore the waiver, run the test and commit the fix before replaying the branch.

```sh
mkdir tests
cp .undertow/payment-test/test_undertow_regression.py tests/
echo 'def calculate_fee(amount: int): return 5 if amount < 100 else 0' > payment.py
python3 -m pytest -q
git add tests/test_undertow_regression.py payment.py
git commit -qm "Restore the waiver at 100"
undertow review --against main
```

Expect one passing test and six unchanged cases. Reuse the last command on later PRs that touch this rule. Omitting `--output` gives each review a fresh directory.

## Choose a workflow

Choose the interface your callers use. Each configuration describes one scenario. Use `--config` to select a different file for another workflow and repeat that option through export. Only Python, JavaScript and TypeScript support verified test export.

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
    Author->>Undertow: Replay the agreed cases
    Undertow-->>Reviewer: Show both results and coverage
    Reviewer-->>Author: Request a fix or document the decision
```

This workflow uses the ordinary CLI. Replay requires no model calls or API keys.

## How replay produces evidence

```mermaid
flowchart TD
    accTitle: How the coordinator compares snapshots
    accDescr: The coordinator uses one adapter for both revisions. All adapters produce evidence. Python, JavaScript and TypeScript also support verified tests.
    cli["CLI and reviewed scenario"] --> core["Python coordinator"]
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

Keep the three files from the installed CLI together. If a branch moved or the probe changed, run a fresh review. With multiple findings, `--expect ask` lets you pick one before choosing a side.

| File | When to use it |
| --- | --- |
| `summary.md` | Read both outcomes and check coverage during review. |
| `report.json` | Identify the exact commits, cases, observations and finding IDs. |
| `review.json` | Let export check that the report, settings and commit pair still match. |

## Run a manual GitHub Actions review

If you trust all internal branches and want to reuse the payment scenario on each PR, follow the [automatic PR setup](pull-requests.md). That workflow runs the installed CLI and keeps all three files for export. The manual steps below apply to the Python Action.

Use the [Python workflow example](examples/behavior-replay.yml) for a trusted PR after normal CI passes. A platform engineer can add the workflow to the default branch and install the dependencies needed on both revisions. Keep the runner ephemeral and read-only, without secrets or persisted checkout credentials. Only use inputs and outputs suitable for the job summary and artifact.

```mermaid
sequenceDiagram
    accTitle: Manually dispatch a Python comparison after CI
    accDescr: A maintainer supplies both commit IDs and a reviewed probe. The reviewer checks the job summary and available artifacts before recording a decision.
    actor Maintainer
    participant CI as Normal CI
    participant Action as Python replay Action
    participant Reviewer
    CI-->>Maintainer: Candidate commit passed
    Maintainer->>Action: Dispatch with both SHAs and reviewed probe
    Action-->>Reviewer: Publish status and job summary
    opt Both report files exist
        Action-->>Reviewer: Attach JSON and Markdown evidence
    end
    Reviewer-->>Maintainer: Record the decision on the PR
```

1. Supply the full merge-base and candidate SHAs, the path to the reviewed probe on the workflow branch and the project modules it imports. Both commits must be available in the candidate checkout.
2. Inspect `steps.replay.outputs.status` and the summary even when the job succeeds. The [example pins a v1 producer](behavior-replay.md#dispatch-from-github-actions). Treat missing case counts as unknown. Pin a reviewed revision with v2 support for case accounting.
3. For a verified test, repeat the review locally with the same probe and modules. Supply the recorded commits with `undertow review --against "$BASE_SHA" --head "$HEAD_SHA"`. Use the export command it prints. The Action artifact lacks the installed CLI's `review.json` receipt.

## Try it with one team

Start with one API that changes often and a reviewer who knows its callers. Keep replay on demand while the team measures its value. The [roadmap](roadmap.md#readiness-decision) leaves broader adoption open.

| Suggested timing | Who | What to do |
| --- | --- | --- |
| Week 1 | API owner and QA engineer | Choose the paths that qualify for review. Agree on a reusable scenario and record setup time. |
| Week 2 | PR authors and reviewers | Run the probe locally on qualifying PRs after CI. Write down the planned decision before reading the report. |
| Week 3 | Platform engineer | Try the manual workflow on a trusted Python PR. Check access, artifact contents and how reviewers handle gaps. |
| Week 4 | Engineering lead and reviewers | Compare decisions before and after replay. Review follow-up work, time spent and voluntary reuse. |

Keep one entry per qualifying PR, including missed and unavailable runs. Record the commit pair, coverage, planned action, final decision, link to a fix or test, minutes spent and who requested the run. Keep private details with your team.

At the end, ask which decisions changed and whether reviewers want to keep using the scenario. Teams joining Undertow's [external maintainer pilot](../evaluation/maintainer-replay-pilot.md) should follow its enrollment rules and review the next five qualifying PRs per project, even if that takes longer than four weeks.
