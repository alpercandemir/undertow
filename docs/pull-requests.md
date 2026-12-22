# Add Undertow to GitHub Actions

Use [one workflow file](#set-up-once) to see how a trusted PR
changes the results callers receive. Everything runs in Actions. You need
no local install, package changes, service account or API key.

[Automatic cases](#automatic-cases) · [Project dependencies](#project-dependencies) · [Read the check](#read-the-check) · [Choose a test](#choose-a-test) · [Troubleshooting](#interrupted-reviews-and-recovery)

## Set up once

**Enable this only where all internal branches are trusted.** A PR can change
the workflow itself. Both commits, probes and preparation code run on a fresh
runner. Use synthetic inputs. Results can appear in logs, summaries and
artifacts. See [security guidance](../SECURITY.md).

1. Copy the complete [preview caller](examples/undertow-pr.yml) into `.github/workflows/undertow.yml` in your repository. Both calls pin `d298be5e9549b038e4cb4d0c8fb1b543705b411d`. For a different build, use the standalone `undertow.yml` beside its `SHA256SUMS` and check both pins. Undertow's own `.github/workflows/undertow.yml` is a legacy callee.
2. Review the [permissions](../SECURITY.md#github-actions-permissions). The review call grants contents and Actions read plus pull requests write. Only the publisher can post feedback. The manual call grants Actions and pull requests read plus contents write. Only the isolated writer can commit a test.
3. Merge the caller into the default branch. Open a trusted internal PR with the same workflow and read **Undertow → Summary**. Opening, reopening or pushing to the PR starts review. A new push cancels outdated work. Local tests cover fork guards. Real fork exclusion remains unverified.

Already using Undertow? Follow the [upgrade and rollback guide](actions-migration.md) before replacing the caller.

### Automatic cases

For example, changing `amount >= 100` to `amount > 100` in a function
declared as `def calculate_fee(amount: int)` produces inputs 99, 100 and 101.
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
Add a reviewed case for behavior that discovery misses.

### Add business cases

To cover additional inputs, commit the following two files to the **target branch** before opening the PR. This example assumes `payment.py` exports `calculate_fee`. The root scenario is separate from the workflow under `.github/`.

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

Reviewed cases run first. Equivalent calls retain both origins and run once. A different observation, argument order or omitted argument can produce a separate case. [Command](command-replay.md) and [HTTP](http-replay.md) scenarios can run alongside automatic cases and produce evidence only.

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

For npm, lock at most 128 packages. Use public registry packages with SHA-512 integrity and ordinary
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

## Read the check

Open the workflow run's **Summary**. Automatic review produces evidence only. A reviewer decides whether to keep a change.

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

### PR feedback

| Evidence | PR conversation | Advisory check and run summary |
| --- | --- | --- |
| Confirmed difference | Update one comment with the input, both outcomes and run link | Review complete. List any skipped cases too. |
| All inputs match with no exclusions, skipped targets or omitted cases | Remove obsolete feedback. Stay quiet on new PRs. | Show how many planned inputs matched. |
| No eligible target | Clear stale findings. No new comment. | Say that nothing qualified. Coverage is unknown. |
| Partial comparison | Keep valid findings. Explain actionable gaps in the same comment. | Show attempted and comparable counts, omissions and reasons. |
| Comparison unavailable | Explain the cause and recovery step once | Show the failure to compare. Leave the behavior question open. |

Even if all attempted cases match, a newly added file can be excluded because it exists only on the PR branch. After an author fix, the earlier finding can disappear while the comment still shows **Partial comparison**. Check exclusions even at 100% comparable coverage.

Open **review / publish** separately. The summary says whether the job
created, updated or cleared feedback, stayed quiet, found current feedback
or could not publish. A stale or denied publication raises a warning and
leaves the original result intact. Always compare the comment's short head
with the current PR and open its exact attempt before relying on it.
If the job cannot verify an older comment, inspect the [recovery limits](architecture.md#pr-feedback)
before retrying.

Comments show bounded typed previews and scenario order. Nontrivial strings
and long values can appear as digests. HTTP requests use input references.
HTTP bodies and command streams stay out of feedback. Inspect the trusted
run for full identities and use only public synthetic values in the first place.

### Review artifacts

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

### Interrupted reviews and recovery

The [workflow deadlines](architecture.md#deadlines) limit the first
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
adoption. Command and HTTP remain report-only. See the [placement rules](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/docs/architecture.md#isolated-verification).
Review evidence survives every refusal.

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
can leave push workflows untriggered. GitHub may also hold several workflows for approval. Review the commit and the listed workflows before choosing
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
finding and observations recur. See the [validation rules](https://github.com/alpercandemir/undertow/blob/evaluation-archive-2026-12-22/docs/architecture.md#isolated-verification).
