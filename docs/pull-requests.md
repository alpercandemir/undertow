# Add Undertow to GitHub Actions

Use [one workflow file](#set-up-once) to see how a trusted PR
changes the results callers receive. Everything runs in Actions. You need
no local install, package changes, service account or API key.

## Current workflow in this checkout

The [review job](../.github/workflows/review.yml) discovers supported changes,
prepares both revisions and saves the comparison. A separate job updates one
[advisory comment](#planned-pr-feedback) when a reviewer should act. A finding
may be intentional. Automatic review generates and verifies zero tests.

**A fresh choice can commit one test to the PR branch.** Leave the finding
open or keep the default `skip` for no change. [Choose a test](#choose-a-test)
only after reviewing the input, both observations and the current head.

## Set up once

**Enable this only where all internal branches are trusted.** A PR can change
the workflow itself. Both commits, probes and preparation code run on a fresh
runner. Use synthetic inputs. Results can appear in logs, summaries and
artifacts. See [security guidance](../SECURITY.md).

**Choose the right file.** For a particular build use the standalone
`undertow.yml` beside `SHA256SUMS` in its candidate artifact. Both calls
must end in the reviewed workflow commit. The [source example](examples/undertow-pr.yml)
can point to a previous preview. The build replaces both pins. Undertow's
own `.github/workflows/undertow.yml` is a legacy reusable workflow.
In this checkout the example matches the [Session 23 build](release-notes.md#session-23-candidate).
Both calls use `d298be5e9549b038e4cb4d0c8fb1b543705b411d`.
See [migration and rollback](actions-migration.md) before replacing an existing job.

1. In your repository open **Code → Add file → Create new file**.
   Name it **`.github/workflows/undertow.yml`**, paste the complete caller
   and use **Commit changes**. Follow your normal review process to land it
   on the default branch before opening a test PR. Keep both
   full commit references together. Keep the caller's review grants of
   `contents: read`, `actions: read` and `pull-requests: write`. The comparison
   job retains only contents read. No root configuration or probe is required.
2. The manual job also needs `actions: read`, `pull-requests: read` and
   `contents: write`. Only its isolated writer gets contents write.
   Check that the PR branch has the same caller. Open a trusted internal
   PR, then open the **Undertow** run and **Summary**. A new push cancels
   outdated comparisons. The guards exclude forks in local tests. The
   [real fork check](release-notes.md#post-release-fork-validation) remains open.

### Automatic cases

For example, changing `amount >= 100` to `amount > 100` in a function
declared as `def fee(amount: int)` produces inputs 99, 100 and 101.
In the [one-file run](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494590612#summary-152369310890)
the two controls matched. The fee at 100 changed from 0 to 5, including
when called alone. Reviewers decide whether the change is intentional.

| Changed declaration on both commits | Inputs the preview tries |
| --- | --- |
| Public top-level Python function with one parameter annotated `int`, `float`, `bool`, `str`, `list[int]` or `list[float]` | Literal numeric boundaries and their neighbors, small fallback values, booleans, short words, or empty and short numeric lists |
| Named direct ESM function in `.mjs`, `.js` or `.ts`, with zero or one simple parameter | No arguments, scalar samples, direct comparison literals or options inferred from property access and optional typed fields |

Discovery reads committed declarations without importing the project.
It considers up to 12 changed source paths, 128 KiB per file, six automatic
targets and 12 inputs per target. It skips ambiguous declarations, changed
arity, unsupported types, indirect exports and stale JS beside TS. A change
inside a helper, a class method or a named constant can go undetected.
Only tested calls have evidence. [Measurements and misses](plans/18-automatic-discovery.md#discovery-measurements)
show where a reviewed case helps.

### Add business cases

Optionally commit one reviewed root `undertow.yml` and any referenced
probe to the **target branch**. The [payment example](engineering-teams.md#choose-the-cases-together)
adds six amounts. Reviewed cases run first. Equivalent direct calls retain
both origins and run once. A different observation, a different argument
order or an omitted argument can result in a separate case. In the
[options example](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494602829#summary-152369352903)
the shared empty object and one new control brought three automatic cases
to four total. Command and HTTP scenarios can run alongside automatic cases.
They produce evidence only.

A configured Python scenario defaults to one finding. Raise `max_findings`
(up to 40) to continue to later controls. Automatic groups allow all 12 inputs
to compare within the time budget. All groups default to two runs per revision.
A difference must reproduce on each side and in isolation.

### Project dependencies

Leave dependency inputs out of the caller. Undertow chooses runtimes from
changed sources and any reviewed scenario. It reads the two commits separately, so a PR
can change a library version along with the code. Check **Project setup**
for the versions and preparation time on each side. A finding describes
the combined change. It cannot identify which edit caused it.

| Project | What to commit |
| --- | --- |
| No external packages | Python modules at the root or under `src/`, or a JavaScript or TypeScript module at the configured repository path. No manifest is required. |
| Python 3.12.16 | A single `requirements.txt` with exact pins such as `six==1.17.0`, or `pyproject.toml` with static `[project].dependencies` such as `["six>=1.16,<2"]`. |
| JavaScript and TypeScript | Matching `package.json` and npm v3 `package-lock.json` in the same directory. The runner uses Node 24.24.0. TypeScript uses the adapter's locked 5.9.3 compiler and a fresh ES module build. |
| Command or HTTP | Keep the existing reviewed scenario and its explicit preparation steps. The runner provides Ubuntu 24.04 and Python. External services are outside automatic setup. |

Automatic Python-only comparisons skip Node and the compiler. A selected
test verification installs both even for Python. Use public PyPI wheels only. One
pin per line, blank lines and comments are supported. Static project
dependencies may use simple version ranges. Prefer pins for reproducibility.
The resolver allows up to 128 packages and five rounds, with no backtracking
across rounds. Dynamic dependencies, extras, direct URLs, local paths, pip
options, source builds, alternate lock tools and combined Python manifests
are unsupported. Use standard wheel versions and simple package names.
The automatic installer does not build the application or process
`setup.py`, `setup.cfg`, Poetry or uv projects.

For npm lock at most 128 packages. Use public registry packages with SHA-512 integrity and ordinary
numeric version specifications. Commit a lockfile even for a manifest that
only sets the module type. Install scripts and binary links are disabled.
Workspaces, optional packages, overrides, install hooks in the lock, local
links, custom registries, alternate package managers and native builds are
outside this preview. See the [native source rules](javascript-replay.md).

Undertow looks for one manifest directory for the selected language in
each commit. For several independent projects, a maintainer can select a
directory in a reviewed **target** `undertow-setup.toml` at repository root.
Its only setting is `root = "services/payments"` (or `root = "."`). Keep the
scenario and probe paths relative to the repository. Python imports resolve
from the selected directory and its `src/`. A JavaScript or TypeScript
module must be inside that directory. A PR changing setup policy cannot use
the new policy to review itself. Review that change separately.

If setup fails, check the named side, project root, runtime constraint,
public package availability and lock consistency. The check stops before
comparison and saves setup diagnostics when available. Never put credentials
or private packages into these inputs.

### Upgrade or roll back

Replace the previous job and copied workflow together in one change.
Upgrade permissions and both pins together. GitHub [refused a contents-only caller](https://github.com/alpercandemir/undertow-showcase/actions/runs/49497909113)
before starting comparison. Leave the old pin in place if your repository
cannot grant comment access. Remove
any separate Undertow PR trigger. Preserve unrelated test jobs. An existing
literal `review.with.requirements` input still selects one reviewed target
file for both Python installs under the same pin rules. Keep it consistent
with the target caller. Remove the override in a separate reviewed migration
to use each commit's own manifest. For subsequent upgrades replace both `uses`
revisions together with the same reviewed SHA. Check for one comparison
on a trusted PR. Restore the previous files and permissions together to
[roll back](plans/16-actions-distribution.md#hosted-evidence).

The manual call grants `contents: write`, `actions: read` and
`pull-requests: read`. Only the isolated writer receives contents write.
Keep the generated caller unchanged on the default branch and PR head.
The supported legacy override uses a single line such as
`    with: {requirements: pins.txt}` directly under `  review:`.
Other caller edits prevent adoption. After upgrades, request a fresh review.
To disable writes, restore a known read-only caller and its grants together.
Rolling back to another write-capable version still permits test commits.

## Read the check

On a new PR or push, open the Undertow check and select the workflow run's
**Summary**. In the [configured payment run](https://github.com/alpercandemir/undertow-showcase/actions/runs/49491023089#summary-152357450106)
all six cases compared. The fee at 100 changed from 0 to 5. That historical run offered both tests. The current review stops at the evidence.

| Result | Check | What to review |
| --- | --- | --- |
| Difference observed | Pass | Read the input and both outcomes. Decide whether callers should see the change. |
| No difference observed | Pass | Compare the planned and comparable counts. Skipped inputs remain open. |
| Comparison unavailable | Fail | Inspect the case reasons and dependencies. A complete report is still uploaded. |
| Project setup unavailable | Fail | Inspect the setup summary and `undertow-setup-<attempt>` diagnostics. No comparison or test is produced. |
| Partial coverage | Varies | Check skipped targets, file limits, failed cases and unconfirmed differences. A valid finding can coexist with gaps. |
| No eligible targets | Pass | Nothing qualified. Coverage is unknown. Check exclusions and consider a reviewed scenario. |
| Invalid configuration or incomplete report | Fail | Check the target file, probe and failing step. Incomplete reports are excluded from upload. |

The job uses the target tip's configuration and probe for both sides, even if
the PR changes them. With full history it compares the common ancestor of that
tip and the PR head (**base**) with the exact PR commit (**head**). This excludes
unrelated target changes and GitHub's synthetic merge. Missing history or an
ambiguous merge base stops the comparison.

### Interrupted reviews and recovery

The [Session 22 candidate](adr/0020-actions-deadlines.md) limits the first
job to ten minutes and the second to four. A long wait between jobs can
prevent publication or delivery. Check the first job's summary and exact
commit pair even if the second job cannot start.

| What happened | What to do in GitHub |
| --- | --- |
| A replacement push canceled the run | Open the latest check on the new head. A canceled run may have no artifact. Disregard older comments until the displayed head matches. |
| A completed review has unavailable or unfinished cases | Keep valid observations. Check the counts, limits and setup diagnostics. Reduce the change or fix the slow case, then request a fresh review. A timeout cannot select a test. |
| Dependency installation failed | Check both committed manifests and public registry availability. Correct the branch or reviewed target policy as appropriate. |
| Feedback was denied or rate limited | Inspect the comparison separately. Check the caller grants and the service status. Wait for recovery before requesting another review. |
| An archive expired or its upload failed | Reopen the trusted PR or push a reviewed update to obtain a fresh run. Do not reuse an old reference. |
| A commit response was lost | Inspect the exact parent, changed paths, test bytes and proof before any further action. Leave an uncertain write alone. A rerun cannot approve it. |

## Choose a test

A repository writer can [select one finding](#select-one-finding) from
a successful review. The verifier rebuilds the ordered plan and prepares
the original dependencies again. It checks the same bytes in isolation
and at their proposed path on both commits. Each check requires a pass
on the chosen side and failure at the generated assertion with the other
recorded observation. A setup error, skip or unrelated failure stops adoption.

| Supported layout | Requirements |
| --- | --- |
| pytest | One top-level `test/` or `tests/` directory with existing test functions. Use a direct one-argument forwarding probe with literal cases, including the automatic probes. Run pytest from the repository root. |
| node:test | One top-level `test/` or `tests/` directory with existing Node tests. Use repository-root `node --test` discovery. Other runners and custom test scripts are unsupported. |
| TypeScript | Use the Node layout with a clean `tsc` build. Use a root JSON `tsconfig.json` with ES2022 target and module, `rootDir` set to `.` and `outDir` set to `dist`. The committed test loads the fresh emitted module. |

Keep inputs and observations public and synthetic. Hidden string literals,
custom Python setup or transformations, ambiguous layouts, links in the
test directory, reserved adapter names and existing destinations can prevent
adoption. Command and HTTP remain report-only. See the [placement rules](adr/0019-selected-test-commit.md).
Review evidence survives every refusal.

The automatic archive `undertow-review-<attempt>` saves `summary.md`,
`plan.json` and `environment.json`. The plan lists all targets, exclusions,
inputs or input digests, origins and report locations. The first scenario
has `report.json` and `review.json` at the root. Further scenarios have
their own reports, receipts and environments under `additional/<index>/`.
An empty plan has no scenario reports. The environment record
includes exact revisions, package identities, hashes and timings. Setup
diagnostics contain only the summary and environment record. A successful manual verification
uploads only `test.txt` and `proof.json` in `undertow-proof-1`. Both archives
request 14 days of retention. Proofs stay out of the project tree.

## Review on a pull request

The [workflow](adr/0016-pr-feedback.md) separates code execution, comment access and branch writes.

1. A maintainer adds one versioned caller to the default branch. The same file
   handles automatic review and the optional **Run workflow** form.
2. Opening, reopening or updating an internal PR starts a review. A new push
   cancels outdated work. Undertow prepares the project and discovers supported
   Python, JavaScript and TypeScript cases without a model or API key.
3. Include a root `undertow.yml` for additional cases such as a payment of exactly
   100. Equivalent cases share one comparison, including its repeated runs. Commands and HTTP need explicit scenarios.
4. Read the check. For a finding, inspect both observations before deciding.
   If you take no action, the review ends with the report.

<a id="planned-pr-feedback"></a>

### PR feedback

| Evidence | PR conversation | Advisory check and run summary |
| --- | --- | --- |
| Confirmed difference | Update one comment with the input, both outcomes and run link | Review complete. List any skipped cases too. |
| All inputs match with no exclusions, skipped targets or omitted cases | Remove obsolete feedback. Stay quiet on new PRs. | Show how many planned inputs matched. |
| No eligible target | Clear stale findings. No new comment. | Say that nothing qualified. Coverage is unknown. |
| Partial comparison | Keep valid findings. Explain actionable gaps in the same comment. | Show attempted and comparable counts, omissions and reasons. |
| Comparison unavailable | Explain the cause and recovery step once | Show the failure to compare. Leave the behavior question open. |

The engine records a comparison status. Read its counts alongside the
reviewer headline. A valid finding can coexist with unsupported values,
unstable repeats, unavailable inputs, skipped cases or a difference that
failed isolated confirmation. Zero attempts give unknown coverage.
An empty plan says **Skipped** and the GitHub review job succeeds.
An unavailable comparison, invalid scenario or failed setup fails that job.

After an author fix, discovery can exclude the new test because it exists
only on the PR branch. In the [release rehearsal](../evaluation/release-validation-2026-12-15.md#github-walkthrough)
all four target cases matched and the earlier finding disappeared. The
same comment then showed **Partial comparison** with one excluded file
and no choice to submit. Check exclusions even at 100% comparable coverage.

Open **review / publish** separately. The summary says whether the job
created, updated or cleared feedback, stayed quiet, found current feedback
or could not publish. A stale or denied publication raises a warning and
leaves the original result intact. Always compare the comment's short head
with the current PR and open its exact attempt before relying on it.
If the job cannot verify an older comment, inspect the [recovery limits](adr/0016-pr-feedback.md#ownership-and-freshness)
before retrying.

Comments show bounded typed previews and scenario order. Nontrivial strings
and long values can appear as digests. HTTP requests use input references.
HTTP bodies and command streams stay out of feedback. Inspect the trusted
run for full identities and use only public synthetic values in the first place.

<a id="planned-test-selection"></a>

<a id="preview-one-finding"></a>

### Select one finding

1. Wait for the latest review to finish successfully. In the PR comment,
   check the short head, input and both outcomes. Copy the full `ut1.` value
   in **Finding reference** on the desired row. For two findings, use the
   second row to select the second input. A case name or ID alone will fail.
2. Follow **Run workflow** in that comment. On the Undertow workflow page,
   click **Run workflow**. Under **Use workflow from**, keep the repository's
   **default branch**. Undertow gets the PR branch from the evidence.
3. Paste the reference into **Copy one finding reference from the latest
   PR comment** (`finding`). GitHub marks this field as required even for
   `skip`. The choice menu warns that `base` and `head` can commit one test
   to the PR branch. Select one option from the table below.
4. Click **Run workflow** once. Open **adopt / verify** for the reviewer,
   time, branch, selected behavior, revisions and evidence. For `skip` the
   process ends here. A successful choice starts **adopt / write**.

| Choice | Meaning for the fee at 100 |
| --- | --- |
| `skip` (default) | Leave the question open. No selection is recorded. |
| `base` | Keep the original waiver. A test for zero could fail on the PR until the author fixes the change. |
| `head` | Accept the new fee of 5. A test for 5 should fail on the original commit. |

Inspect the linked commit and proof. Expect exactly one new regular test file
on the original PR branch. For example, `tests/test_payment_fee_<id>.py`
includes the first 12 characters of the finding ID. No application code or
existing test changes. The writer refuses default and protected branches.
If the commit is unconfirmed, inspect the branch and attempt before taking
further action. Never resubmit an uncertain write.

**Project CI is separate.** The summary reports Actions runs visible at the
new commit when the writer checked. Open the PR checks for later results.
A [GitHub token push](https://docs.github.com/en/actions/concepts/security/github_token#when-github_token-triggers-workflow-runs)
can leave push workflows untriggered. During [hosted acceptance](plans/21-test-commit.md#hosted-acceptance)
GitHub displayed **2 workflows awaiting approval** on each PR after the
test landed. Review the commit and the listed workflows before choosing
**Approve workflows to run**. That button can start multiple jobs.
If your project suite supports manual runs, you can instead run just that
suite on the PR branch and check the exact SHA. Neither action selects
another test. Leave the original decision run alone.

If keeping base breaks the suite, request a separate author fix. A later
finding needs a new comparison and a fresh choice on the current head.

A failed **adopt / refuse** job means the dispatch used the wrong branch.
**Check current PR head** can mean the source is the default branch or the
saved reference could not be matched to the live PR head. Check the named stage and use a fresh
dispatch on the default branch with current write access. After a push,
target update, review rerun or expired artifact, wait for a fresh review
of the current pair and copy its new reference. Rerunning an old decision
cannot refresh it. A new head invalidates a choice even when the same
finding and observations recur. See the [validation rules](adr/0018-decision-preview.md).
