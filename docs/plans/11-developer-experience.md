# Session 11 · Installable CLI and first review

> **Transition note · 2026-12-15** — The installed CLI remains an internal engine and contributor tool. [Session 16](16-actions-distribution.md) moves team onboarding to a versioned caller.

**Requires 09 and 10.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Configuration](../adr/0003-project-configuration.md) · [Monorepo](../adr/0004-monorepo.md) · [Native export](09-native-export.md) · [HTTP](10-http-replay.md)

Make the first successful comparison possible from a project's own directory. Use the actual adapter commands and prerequisites from 06–10. Prioritize a path that needs no handwritten probe for a supported example.

## First failing example

Install a local build in a clean environment outside the source checkout. From a disposable two-commit example, run the installed command to initialize, diagnose, review and export where supported. Record the first manual intervention or failure. Repeat with the source checkout absent from import paths.

## Work in order

1. Package a console entry point and required schemas, worker files and adapter metadata. Test installation from a built distribution. Keep optional runtime requirements explicit. Preserve documented action and script paths.
2. Implement `undertow init` with editable deterministic suggestions, an explicit fallback for ambiguous projects and protection against overwriting user files. Implement `undertow doctor` for Git refs, runtimes, toolchains and configuration diagnostics.
3. Connect `undertow review` to the reviewed configuration, merge base, evidence location, partial coverage and case selection. Connect `undertow export` to saved evidence, identity checks and two-sided verification. Support noninteractive use with predictable exit codes.
4. Update the README, contributor checks, local guide and examples. Show one quick path first, then a capability table and troubleshooting. Defer standalone discover, replay, report and adapters commands unless needed for the core workflow.

## Acceptance

- [x] A fresh local installation works outside the source tree. Repeating initialization preserves user edits. Missing prerequisites produce an actionable diagnostic.
- [x] A maintainer can complete a supported scenario without authoring a probe, select a finding and verify a native test. A command-only review explains its available operations.
- [x] Python, JS/TS, command and HTTP examples are discoverable. No optional runtime is needed just to show help or use the Python path.
- [x] Record elapsed time, setup steps, prerequisites and any manual intervention. Compare with the five-minute target and document gaps for 12.

Run common checks, packaging smoke tests and the four example paths. Build locally. Publishing a package is outside this session.

## Handoff

2026-12-14 · Started at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 37 modified and 91 untracked files from Sessions 01–10. Saved the baseline. Verified the 09 and 10 handoffs, coordinator, v1 contract, adapters, schemas, fixtures and both exporters. Scope includes installation, four commands, onboarding and their checks and guides. Two clean attempts, including one with the source off the import path, failed before installation. No pyproject.toml or setup.py existed, so no command was available.

2026-12-14 · **Local review range.** All 128 starting paths remain present, 101 byte-identical. The diff from `e5d4f74` includes 01–10. Compared with the saved start, changes cover [packaging](../../pyproject.toml), [installed tests](../../tests/installed_cli.py), [build check](../../scripts/check-install.sh), CI, [configuration](../../schema/undertow-v1.schema.json), the [package](../../src/undertow/), README, contributing, security, guides, [ADR 0009](../adr/0009-installed-review.md) and planning records. Preserved checkout wrappers, coordinator, wire contract, historical results and frozen inputs.

### First run and repairs

- Rebuilt the wheel from the sdist. The first wheel could show help but looked outside the package for its protocol schema. Both schema loaders now use packaged resources when installed. Repeated the original two-commit project outside the checkout with PYTHONPATH unset, safe import paths and no Node. All four commands worked, with 6/6 comparable and verified base pass, head failure.
- Red tests exposed a missing input at a threshold of 50, a renamed scenario still allowing a draft, an installed worker losing site-packages, a surviving child on interruption and a receipt treating boolean true as version 1. The fixes preserve numeric boundaries, bind the reviewed settings and report, remove only the worker's added import path, unwind program groups and check version types.
- Initialization preserved edited files and refused collisions. A mixed or ambiguous project can select an adapter or declaration. Missing Git, refs, unique merge base, tools, workers, schemas, Node versions, compiler or pytest have checks. Doctor cannot predict arbitrary imports, preparation outputs or external effects.

### Timed onboarding

Ran the [README commands](../../README.md#first-review) under zsh on macOS 27.2.1 arm64 with Python 3.12.13, pip 25.0.1, Git 2.54.0 and system utilities. Used a fresh HOME, temporary venv, disabled pip cache, no PYTHONPATH, no user packages and no Node or npm on PATH. Checked the installed import path. Three prerequisite checks took 0.019 s before the clock below. Python, Git, cp, shell utilities, source and network access already existed. Installing those tools and acquiring the checkout were unmeasured. A first restricted PATH omitted uname and activation warned. Restored that standard utility and repeated from a fresh environment.

| Step | Seconds | Cumulative seconds |
| --- | ---: | ---: |
| Temporary directory, venv and activation | 1.278 | 1.278 |
| Local build and pip install with pytest extra | 5.048 | 6.325 |
| Create project and both commits | 0.079 | 6.405 |
| Initialize | 0.577 | 6.981 |
| Show files and diagnose | 0.133 | 7.114 |
| First comparable result and first confirmed finding | 0.605 | 7.720 |
| Verify exported test | 0.591 | 8.311 |

18 shell commands including setup, inspection and four Undertow calls. No handwritten probe or intervention in the measured run. Wall time sampled after each command. Both result milestones became visible together. **7.72 s meets the five-minute target on this machine.** This scripted exercise excludes human reading and decision time. Separately, a new venv took 1.28 s and installing a prebuilt wheel plus Python dependencies without pip cache took 3.04 s, excluding the earlier build.

Stock `95536c16d68a10677426422937217b91fb5df35e` → `fb96c30ea45196fd106ccb0e4e3f5320cc64b391` compared six inputs. Only zero changed to false. Evidence ID `676a0d7dc7fed484b8b279b4d792d3669a56bece911a73d6dd90cf2de96f185f`. Both proofs matched the saved bytes. Independent pytest passed on base and failed at the generated assertion on head with false.

### Checks and acceptance

- Used pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, build 1.6.1 and Hatchling 1.33.0. [Common checks](../../AGENTS.md#checks-from-the-repository-root) ran 48 focused and 237 full tests with no skips or unexpected failures. The historical configuration table and helper thresholds remain expected failures. Reliability 10, v1 27, coordinator 4, Python adapter 12, command 21, three fixtures separately and HTTP 21 passed. Both reference workers, Python, command and HTTP each passed six shared checks.
- Node v24.22.3 and v26.9.0 each passed 40 native checks, six shared checks and all 23 installed distribution tests. npm 11.19.1 rejected an absolute prefix during one clean install. Running npm ci inside the installed adapter directory worked with locked TypeScript 5.9.3. Both distribution runs used a clean public export and the archive's tests. Five installed smoke checks also passed on Python 3.14.7.
- Repeated installed fixture reviews had identical report bytes. Both JS and TS queries changed from `"?page=2"` to `""`. Each base choice passed on base, with the empty string at the head assertion and matching test hashes. Python, Node and C command fixtures changed free to paid at 50 only (Apple Clang 21.0.0). HTTP retained status 201 with discount 0 changing to null. Both execution-only adapters refused export. Interactive selection, explicit later IDs, both choices, drafts, stale inputs and unrelated verification failures were exercised.
- All five fresh replay examples matched stored revisions, typed findings, exported test bytes and results. 21 ordinary tests passed per side. Only the exported assertion failed on base for credit-split and on head for the other four. Public check passed on 420 files and `git diff --check` passed.

**Completed locally on 2026-12-14.** No publication or hosted CI run. Use trusted local evidence and disposable environments. Human onboarding and external adoption remain open questions for [Session 12](12-stabilization.md), which has not started.

### Installation guide follow-up

2026-12-14 · Documentation only, starting clean at `69ebbc312a46852b6c3b75e63c8840181cd994dc`. The local diff covers the [README](../../README.md#install-the-cli), [installation guide](../installation.md), contributor timing instructions, roadmap and this handoff. Running the local `.[pytest]` install inside the target project failed because it lacked Undertow’s package metadata. The pinned GitHub install worked there. A shipping function without annotations produced no suggestion. The manual probe and command examples each compared three cases and found only the change at 50.

With Python 3.14.7 on macOS, checking existing prerequisites took 0.03 s. A scripted run with a fresh home installed the pinned CLI in 10.29 s, compared 6/6 stock inputs by 12.25 s and verified base by 13.34 s. This includes the GitHub download and excludes human reading and decisions. The installed HTTPX walkthrough compared 3/3, showed both query changes and verified head for the empty dictionary. The historical HTTPX suite was outside this check.

53 focused tests passed. The full suite ran 255 with the two expected historical failures and no skips. All five replay examples matched the saved verification results. All 27 installation checks passed on Node 26. Public content and whitespace checks passed. No CLI change or publication. Recheck the GitHub pin and expected version together when updating the installation example.
