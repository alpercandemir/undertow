# Run Undertow on pull requests

Copy [undertow-pr.yml](examples/undertow-pr.yml) into your project to run the
[installed CLI](installation.md) on each internal PR. Reviewers get a GitHub
Actions summary and can download the evidence to verify a test locally. The
example runs alongside your existing CI and leaves test selection to a reviewer.

See [the one-line payment PR](https://github.com/alpercandemir/undertow-showcase/pull/9)
and its [Actions summary](https://github.com/alpercandemir/undertow-showcase/actions/runs/49479365949#summary-152318783359).
Both existing tests passed. Undertow found that a payment of 100 now incurs a fee of 5.

**Use this only if you trust the code on every branch in the repository.**
Being in the same repository does not establish trust. A PR can change the
workflow itself. Both commits run with the runner's permissions. Keep the
disposable runner read-only, omit secrets and use public examples. Inputs and
results can appear in logs, summaries and artifacts. See [security guidance](../SECURITY.md)
and [GitHub's secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).
If you need to approve individual commits first, use the
[manual Python workflow](behavior-replay.md#dispatch-from-github-actions) or
[review locally](../README.md#review-your-branch).

## Set up once

1. Pick one question for reviewers. For example, does a payment of 100 still
   qualify for free processing? Use the [payment configuration and probe](engineering-teams.md#choose-the-cases-together)
   with the sample `payment.py`, or [prepare your own scenario](installation.md#review-your-branch).
   Try it locally and inspect the inputs and outputs.
2. Merge the reviewed `undertow.yml` and any probe into the **target branch**
   before enabling the check. Add `.undertow/` to `.gitignore`. The job reads
   these scenario files from the target tip even when the PR edits them.
3. Save [the complete workflow](examples/undertow-pr.yml) as
   `.github/workflows/undertow-pr.yml`. The example installs the pinned CLI
   in a fresh Python environment. The payment example needs nothing else.
   For your project, edit the install step to add dependencies for both
   commits. For example, uncomment the pip line if the target branch's
   `requirements.txt` supplies them. Keep application source out of that install.
   For other runtimes, also [prepare the required tools](installation.md#optional-native-tools).
4. Open a PR from another branch of the same repository. In **Actions → Undertow
   PR review**, open the run for that commit. For the [payment change](engineering-teams.md#create-a-practice-branch),
   expect six comparable cases. Only the payment of 100 changes, from 0 to 5.

The check runs on open, reopen and pushes to the PR branch. It skips forks.
To run only after your tests pass, move the `review` job into your existing
`pull_request` workflow and set `needs: tests` on that job, replacing `tests`
with your test job ID. Preserve the branch guard and set `permissions: {contents: read}`
on the job. Keep the check optional while evaluating it.

## What the job compares

The checkout uses the event's target SHA and [full history](https://github.com/actions/checkout#fetch-all-history-for-all-tags-and-branches).
In that checkout, `HEAD` is the target tip. The workflow sets `HEAD_SHA` to
[the PR's exact head](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
and runs the equivalent of this command.

```sh
undertow review --against HEAD --head "$HEAD_SHA"
```

Undertow finds the common ancestor of those two commits and compares it with
the PR head. This excludes unrelated work added to the target branch and
avoids testing GitHub's synthetic merge commit. The same scenario runs on both
snapshots. A missing commit or ambiguous merge base stops the comparison.

## Read the check

| CLI outcome | Check | Review action |
| --- | --- | --- |
| `observed_difference` | Pass | Review the input and both outcomes. Decide whether callers should see the change. |
| `no_observed_difference` | Pass | Check how many planned cases were comparable. Skipped cases remain open. |
| `unavailable` | Fail | Inspect the summary and case reasons. A complete report is still uploaded. |
| Missing configuration or incomplete output | Fail | Check the step log and [setup](installation.md#troubleshooting). An incomplete report is excluded from upload. |

The job requests no write access and posts no PR comments. The
`undertow-review-<attempt>` artifact contains `summary.md`, `report.json` and
`review.json` for 14 days. The older [manual Action](examples/behavior-replay.yml)
produces only the first two files. For that path, [repeat the comparison locally](engineering-teams.md#run-a-manual-github-actions-review)
before exporting a verified test.

## Export a test locally

For a trusted Python or JS/TS finding, [install the CLI](../README.md#install-the-cli)
and the project dependencies. In a local checkout with both commits available,
use the same configuration and probe as the target branch at the time of the
run. Extract the three files together into a fresh `.undertow/pr` directory.
Check the commit IDs against the PR and review the input and both outcomes.

```sh
cat .undertow/pr/summary.md .undertow/pr/review.json
base=$(python -I -c 'import json; print(json.load(open(".undertow/pr/review.json"))["base"])')
head=$(python -I -c 'import json; print(json.load(open(".undertow/pr/review.json"))["head"])')
undertow export --against "$base" --head "$head" --evidence .undertow/pr --expect ask
```

For the payment example, choose `base` if the waiver still includes 100.
Expect `base pass · head fail`. Choose `head` for an intentional change, or
`skip` to keep only the evidence. Inspect the generated test, then run it
with your own suite before adopting it. Commands and HTTP scenarios end
with the report.
