# Running a fresh Undertow session

Use one checkout containing the [roadmap](roadmap.md), the plans and the prerequisite code. Open a fresh conversation at the repository root for each row. A separate worktree or clone only sees files present in its checkout. Check that these documents and any prerequisite implementation changes have traveled with it.

## Implementation prompt

```text
Read AGENTS.md and docs/roadmap.md. Execute only the next ready
implementation plan, resuming an in-progress plan first. Read its
prerequisites, decisions and previous handoff. Check the actual checkout.
Use test-driven development, keep unrelated edits intact and verify
the acceptance criteria. Update the plan and roadmap with evidence.
Report what changed, what passed, any gaps and the next session.
Stop after this plan.
```

For an explicit session, replace the selection sentence with “Execute only Session 01 after checking its prerequisites.” Use the actual number. The plan's acceptance checkboxes and handoff carry the detail. A session can span several small changes. If interrupted, resume the same number.

## Actions sessions

For Sessions 16–23 read [the lifecycle](adr/0012-actions-lifecycle.md),
[the decision rules](adr/0013-test-adoption.md) and [permissions](../SECURITY.md#planned-github-actions-permissions).
Start from the [current PR guide](pull-requests.md). The earlier session
plans and evidence describe their original checkpoints.

1. Reproduce the plan's first failure, then add the smallest change and run
   the [common checks](../AGENTS.md#checks-from-the-repository-root). Run
   [installed checks](../CONTRIBUTING.md#installed-command) for package or
   workflow changes and actionlint on affected callers and callees.
2. Use the plan's hosted check on an authorized disposable repository with
   synthetic inputs and trusted branches. Record the caller and callee SHAs,
   PR base and head, run and attempt, evidence, actual permission grants,
   checks, visible output and remaining limitations. Avoid private identifiers
   in public notes. Exercise writes only in an approved test branch.
3. If the hosted check is outstanding, record the exact gap and next action.
   Keep the session open. Dry runs and previous showcase runs provide supporting
   evidence only. Publication and pilot enrollment require separate authorization.

## Independent review prompt

```text
Read AGENTS.md, docs/roadmap.md and the plan for Session NN.
Review only that session's changes and its acceptance evidence.
Identify the actual base and candidate from the handoff and Git.
Include relevant uncommitted and untracked files in the review.
Run the relevant checks and independently reproduce the highest-risk case.
Report findings by severity with paths, lines, impact and reproduction.
Identify unmet criteria and residual risks even if no defect is found.
Leave project files unchanged.
```

Replace NN with the session number. For a committed branch compare its merge base with the target against its head. For local work use the recorded starting state and changed paths. Keep review fixes in the originating session and repeat affected checks before moving on.

## Handoff

At start mark the selected row **In progress**. Record the starting revision, pre-existing overlapping edits and intended scope. At the end check only criteria supported by evidence. Add a dated entry under the plan's Handoff heading using this format.

```text
Date and scope
Starting revision and relevant pre-existing changes
Changed paths and review range or local diff description
First failing example and result after the change
Checks run, counts, expected failures and skipped checks
Acceptance evidence and remaining risks
Next action or exact condition for resuming
```

Update [the queue](roadmap.md#implementation-queue). Mark the session Done only when its criteria pass. Promote newly eligible rows to Ready. If work remains use In progress or Blocked and leave the next concrete action. Keep records short and durable. Temporary directories and personal paths do not belong in the handoff.

## Session 00 baseline

Planning started from `5996974` with local edits already in progress. In that checkout `discover.py` imports a new sibling `git_snapshot.py`. The committed revision obtains the helper from the earlier test-replay action. Follow the actual import in your checkout and keep the helper and its caller together. Preserve pending cleanup of older actions. Session 06 found the earlier action import and moved behavior replay to [the package Git helper](../src/undertow/git.py).

At planning time the working tree ran 52 regression tests with two expected failures in the historical source-review suite. All five examples verified the intended side. These counts describe that checkout only. The local public-content check flagged two existing untracked skill symlinks under `.claude/skills/`. Recheck locally and distinguish that condition from changes introduced by a plan.

The [current guide](behavior-replay.md) documents the working Python commands. The Python commands use the [v1 adapter contract](adapters.md). The [command checkout entry point](command-replay.md) reads project configuration. The [native checkout](javascript-replay.md) also reads this configuration format and supports editable discovery. See the [installed CLI](installation.md) for the project-root workflow.
