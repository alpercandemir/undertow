# Review scenarios in GitHub Actions

**For a Python project with tests, use [`undertow try` in GitHub Actions](pull-requests.md) instead.** It is shorter, needs fewer permissions and finds more. The automatic cases on this page found none of 18 known Python changes in our [evaluation](../evaluation/try.md).

This older workflow compares JavaScript, TypeScript, commands, HTTP services and inputs that you write yourself. Everything runs in Actions. You need no local install, service account or API key.

## Set up once

**Enable this only where all internal branches are trusted.** A PR can change the workflow itself, and both commits run on the runner. Results can appear in logs, summaries and artifacts, so use synthetic inputs. See the [security guidance](../SECURITY.md).

1. Copy the [caller](examples/undertow-pr.yml) to `.github/workflows/undertow.yml` in your repository. It pins `6380194c489171a02a2a1dbb2a35035bc1c44554`. For a different build, use the standalone `undertow.yml` beside its `SHA256SUMS` and check the pin. Undertow's own file with that name is a legacy callee.
2. Check the [permissions](../SECURITY.md#github-actions-permissions). The call grants contents and Actions read plus pull requests write, for one comment. No job can change your code.
3. Merge the caller into the default branch. Open an internal PR and read **Undertow → Summary**. Opening, reopening or pushing starts a review, and a new push cancels an outdated one. Local tests cover the fork guards. Real fork exclusion remains unverified.

Already using Undertow? See [how to upgrade and roll back](actions-migration.md).

### Automatic cases

Changing `amount >= 100` to `amount > 100` in `def calculate_fee(amount: int)` produces the inputs 99, 100 and 101. In a [real run](https://github.com/alpercandemir/undertow-showcase/actions/runs/49494590612#summary-152369310890) the two controls matched and the fee at 100 changed from 0 to 5.

| Declaration changed on both commits | Inputs |
| --- | --- |
| Public top-level Python function with one parameter annotated `int`, `float`, `bool`, `str`, `list[int]` or `list[float]` | Literal thresholds and their neighbors, small numbers, booleans, short words, or empty and short lists |
| Named direct ESM function in `.mjs`, `.js` or `.ts` with zero or one simple parameter | No arguments, simple values, literals from comparisons, or options inferred from property access and optional typed fields |

Discovery reads committed declarations without importing the project. It considers up to 12 changed files of at most 128 KiB, six targets and 12 inputs per target. It skips ambiguous declarations, changed parameters, unsupported types, indirect exports and stale JS beside TS. A change inside a helper, a method or a constant can go unnoticed.

### Add business cases

To cover more inputs, commit an `undertow.yml` and its probe to the root of the **target branch** before opening the PR. The [scenario format](installation.md#write-a-scenario-by-hand) is the same as for a local review. [Command](command-replay.md) and [HTTP](http-replay.md) scenarios work too.

Reviewed cases run first. A call that is also found automatically runs once and keeps both origins. A Python scenario stops at one finding unless you raise `max_findings` (up to 40).

### Project dependencies

Undertow reads each commit's manifest separately, so a PR can change a library version along with the code. A finding describes the combined change. **Project setup** in the summary lists the versions on each side.

| Project | What to commit |
| --- | --- |
| No external packages | Python modules at the root or under `src/`, or a JavaScript or TypeScript module at the configured path |
| Python 3.12.16 | One `requirements.txt` with exact pins such as `six==1.17.0`, or `pyproject.toml` with static `[project].dependencies` |
| JavaScript and TypeScript | Matching `package.json` and npm v3 `package-lock.json` in one directory. The runner uses Node 24.24.0 and the adapter's locked TypeScript 5.9.3. |
| Command or HTTP | The scenario with its own preparation steps. The runner provides Ubuntu 24.04 and Python. |

- **Python.** Public PyPI wheels only, up to 128 packages in five rounds without backtracking. Dynamic dependencies, extras, URLs, local paths, pip options, source builds, other lock tools and two Python manifests together are unsupported. The project itself is not built.
- **npm.** At most 128 public registry packages with SHA-512 integrity and ordinary numeric versions. Commit a lockfile even if the manifest only sets the module type. Install scripts and binary links are disabled. Workspaces, optional packages, overrides, custom registries and native builds are unsupported.
- **Several projects in one repository.** Undertow expects one manifest directory per language. To choose one, commit `undertow-setup.toml` with `root = "services/payments"` to the root of the target branch. Scenario and probe paths stay relative to the repository. A PR cannot use its own change to this file.

Never put credentials or private packages into these inputs.

## Read the check

Both sides use the target branch's configuration and probe, even if the PR changes them. **Base** is the common ancestor of the target tip and the PR head. **Head** is the exact PR commit, not GitHub's merge commit.

| Result | Check | What to do |
| --- | --- | --- |
| Difference observed | Pass | Read the input and both outcomes. Decide whether callers should see the change. |
| No difference observed | Pass | Compare the [planned and comparable counts](behavior-replay.md#coverage). Skipped inputs remain open. |
| No eligible targets | Pass | Nothing qualified, so coverage is unknown. Consider a reviewed scenario. |
| Partial coverage | Varies | Check skipped targets, limits and failed cases. A valid finding can coexist with gaps. |
| Comparison unavailable | Fail | Read the case reasons. The report is still uploaded. |
| Project setup unavailable | Fail | Check the named side, the project root and the manifests in the setup summary. |
| Invalid configuration or incomplete report | Fail | Check the target branch's files and the failing step. |

### PR feedback

One comment shows confirmed differences and gaps that need action. A clean comparison removes it, and a new PR without findings gets none. Compare the short head in the comment with the current PR before relying on it.

**review / publish** says whether the comment was created, updated or cleared. A stale or denied publication raises a warning and leaves the comparison intact. Comments show short typed values. Long strings can appear as digests, and HTTP bodies and command output stay out.

A newly added file is excluded because it exists only on the PR branch, so a comment can still say **Partial comparison** after a fix.

### Review artifacts

`undertow-review-<attempt>` holds `summary.md`, `plan.json` and `environment.json`. The plan lists targets, exclusions, inputs and report locations. The first scenario has `report.json` and `review.json` at the root, and further ones are under `additional/<index>/`. A failed setup uploads `undertow-setup-<attempt>` instead. Artifacts are kept for 14 days.

### Interrupted reviews and recovery

| What happened | What to do |
| --- | --- |
| A newer push canceled the run | Open the latest check. Ignore older comments until the displayed head matches. |
| Cases are unavailable or unfinished | Keep the valid results. Reduce the change or fix the slow case, then request a new review. |
| The publisher did not start or was denied | Read the first job's summary. A long wait between jobs passes the [deadline](architecture.md#deadlines). Check the grants and the service status. |
| An older comment cannot be verified | Read the [recovery limits](architecture.md#pr-feedback) before retrying. |
| An archive expired or failed to upload | Push an update or reopen the PR for a fresh run. |

## Keep a result as a test

Undertow never writes to your branch. To save a result, check out the PR branch and run a local command. [`undertow keep`](installation.md#keep-a-result-as-a-test) works on a finding of `undertow try`. [`undertow export`](installation.md#review-your-branch) works on a Python, JavaScript or TypeScript scenario.
