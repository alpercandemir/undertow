# Undertow v1.0 readiness · 2026-12-14

## Executive summary

**Delay v1.0.** Local technical validation supports on-demand use with trusted inputs on the tested systems. Nine selected tests independently passed on the chosen commit and failed at the generated assertion with the recorded observation on the other. This validates those choices. A reproducible difference alone says nothing about which behavior is correct.

**Adoption remains open.** Neither prospective pilot has a qualifying review on record. The best next product decision depends on observing maintainers use a probe again. The candidate also needs a reviewable commit and hosted checks on that exact tree. Completion of [Session 12](../docs/plans/12-stabilization.md) authorizes no release.

## Candidate identity

The starting point was local main at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f`, one commit ahead of origin/main. HEAD contains the plan. The working tree supplied implementation from Sessions 01–11, with 38 modified and 101 untracked paths, none staged. All 420 original files remain, 403 byte-identical to the start. The review covered the whole working tree including untracked sources. The final assessment adds this report and updates the plan and queue.

| SHA-256 over sorted manifest records | Before stabilization | Final validation |
| --- | --- | --- |
| 418 candidate files | `26e16d15b486c34e5271b048694235931211a9654226e25fa86df77512c1ac5f` | `204bc683bf62447d7a6ece3739cf3577a8b9c6da86e79783172e7b247fdda8bc` |
| 138 of those paths changed from HEAD or untracked | `bb278bb1e117e61e817889e942b5b6c06f602bca24ca19fe4d9bb1ee1d16b9db` | `fff10bda81bb9f866f13eb373df6a54824855a15cd20424b75d3e21c7597d9a6` |

Recompute at the repository root. Only the three assessment documents are excluded to avoid circular hashes. The first digest is independent of staging and remains useful after committing. The second is relative to this HEAD. Each record covers executable bits in octal, file SHA-256 and the raw relative path. The same two results were checked inside Linux.

```sh
git rev-parse HEAD
git status --short --branch -uall
python3 -B - <<'PY'
import hashlib, os, subprocess
from pathlib import Path
def paths(*args):
    return set(subprocess.check_output(["git", *args]).split(b"\0")) - {b""}
all_files = paths("ls-files", "-co", "--exclude-standard", "-z")
changed = paths("diff", "HEAD", "--name-only", "-z") | paths("ls-files", "-o", "--exclude-standard", "-z")
exclude = {b"docs/roadmap.md", b"docs/plans/12-stabilization.md", b"evaluation/readiness-2026-12-14.md"}
for files in (all_files, all_files & changed):
    digest = hashlib.sha256()
    for name in sorted(files - exclude):
        p = Path(os.fsdecode(name))
        assert p.is_file() and not p.is_symlink()
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        digest.update(f"{p.stat().st_mode & 0o111:o} {sha} ".encode() + name + b"\n")
    print(len(files - exclude), digest.hexdigest())
PY
```

The local Hatchling build produced `undertow-0.10.0.tar.gz` (72 files, SHA-256 `702804546f81564352233afec7a6d9a0b956419591ccaf83f06b9544a48ef6b4`) and `undertow-0.10.0-py3-none-any.whl` (53 entries, `fc17308de525c43eaf8b3e60d5a6d044520b395c1f21ae68da5e9bbbe9f43f75`). These identify the inspected build. The worktree digests cover tests and guides too. A clone of this HEAD alone cannot reproduce the assessment.

## Environment and reproduction

- macOS 27.2.1 arm64, zsh, Git 2.54.0, Apple Clang 21.0.0, Python 3.12.13, pip 25.0.1, build 1.6.1 and Hatchling 1.33.0. Node 24.22.3 and 26.9.0, npm 11.19.1 and locked TypeScript 5.9.3. Additional installed checks on Python 3.11.15, 3.13.15 and 3.14.7 used Node 26.
- Independent local Docker run on Debian 12.15 Linux aarch64, Python 3.12.16, pip 25.0.1, Git 2.39.5, GCC 12.2.0, Node 24.24.0, npm 11.21.3 and TypeScript 5.9.3. The image used `python:3.12-bookworm` with Node and npm copied from `node:24-bookworm`. For a separate native and installation run, put the npm distribution `node-linux-arm64@26.9.0` first on PATH. No host virtual environment, dependencies or Git configuration were mounted.
- Main environments used pytest 8.3.5, jsonschema 4.25.1 and PyYAML 6.0.3. The [HTTPX walkthrough](../README.md#what-changed-in-httpx) used its separate pins including httpcore 1.0.9 and anyio 4.9.0, with the locally available bare history. IANA time zones and loopback sockets were available.

Start with [First review](../README.md#first-review) in a clean source copy. Then use the [test environment](../AGENTS.md#checks-from-the-repository-root), with history present. Keep generated output outside the checkout. For the Linux copy, run `git bundle create "$work/history.bundle" HEAD` and `python3 -B scripts/public-check.py --export "$work/candidate"`. Transfer both with `python3 -m tarfile -c` using relative paths. Extract as the test user, clone the bundle with `git clone --no-checkout history.bundle history`, move that disposable clone's .git into candidate, run `git read-tree HEAD` there and check the fingerprints. This retains the pinned object and all local files. An initial transfer retained host ownership. A second included macOS metadata files and two TypeScript fixture errors. Discarded both attempts. The clean transfer omitted those files.

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install pytest==8.3.5 jsonschema==4.25.1 PyYAML==6.0.3 build==1.6.1
npm ci --prefix src/undertow/javascript --ignore-scripts --no-audit
python3 -B -m unittest discover -s tests -p 'test_behavior_replay.py' -v
python3 -B -m unittest discover -s tests -v
python3 -B evaluation/replay-examples/run.py --output "$work/examples"
cmp "$work/examples/verification.json" evaluation/replay-examples/results/verification.json
for suite in replay_reliability adapter_contract coordinator python_adapter 'command*' command_fixtures 'http*'; do
  python3 -B -m unittest discover -s tests -p "test_$suite.py" -v
done
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py"
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py" --full
for adapter in python command http; do
  python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/${adapter}_contract.py"
done
python3 -m build --outdir "$work/dist"
python3 -B scripts/public-check.py --export "$work/source"
git diff --check
```

Repeat the [native checks](../CONTRIBUTING.md#native-javascript-and-typescript) and `bash scripts/check-install.sh` with each Node major first on PATH in a clean copy. Include the shared JavaScript contract, NativeProof subset and checkout export suite. Use the [Python reference commands](../CONTRIBUTING.md#reference-commands-for-the-python-migration) for stock-feed and repeat branch review for each example with its own probe, module name (replace hyphens with underscores) and choice below. Check both [adapter examples](../docs/adapters.md#run-the-fixture). For the [command](../docs/command-replay.md#try-the-example), [native](../docs/javascript-replay.md#try-both-projects) and [HTTP](../docs/http-replay.md#try-the-example) guides, set both Git author and committer dates to `2000-01-01T00:00:00Z`. Compare each checkout report with two installed reviews. Run each [saved node:test](../docs/javascript-replay.md#run-the-saved-test-independently) on both Node versions. Expect exit 1 on the opposite side.

## Onboarding

The first check used the 18 commands in the README in order, starting with mktemp. The source copy, HOME, virtual environment and target project were disposable. PATH supplied Python, Git and system tools without Node or npm. pip caching and user packages were disabled, PYTHONPATH absent. The import resolved inside the installed environment. The table gives cumulative wall seconds sampled after shell commands, with prerequisite checks outside the timer.

| Milestone | [Session 11](../docs/plans/11-developer-experience.md#timed-onboarding) | Initial candidate | Final candidate |
| --- | ---: | ---: | ---: |
| Python, Git and cp checks only | 0.019 | 0.019 | 0.020 |
| venv activated | 1.278 | 1.225 | 1.376 |
| Local build and installation complete | 6.325 | 6.595 | 6.499 |
| Two commits ready | 6.405 | 6.674 | 6.597 |
| init complete | 6.981 | 7.268 | 7.114 |
| File inspection and doctor complete | 7.114 | 7.398 | 7.348 |
| First comparable result and first finding | 7.720 | 8.161 | 8.179 |
| Verified export | 8.311 | 8.820 | 9.068 |

On the final run installation after activation took 5.123 s, init 0.516 s, review 0.831 s and export 0.889 s. The first comparison was 0.459 s slower than the baseline and well inside 300 seconds. One intermediate build reached review at 7.673 s and export at 8.279 s. These are individual scripted runs under varying load. No inference about speed changes or human usability follows.

Four Undertow commands, 14 setup and inspection commands, zero manual interventions during each measured run. No handwritten probe. The dirty-tree message after init can surprise a newcomer because the generated files are uncommitted. They supply reviewed settings and input while target sources come from commits. Python, Git, cp, network access and source acquisition were prerequisites. Their installation time, reading, judgment and project-specific dependency setup were unmeasured. Separate negative controls and compiler setup were outside the timer.

## Technical validation matrix

Counts overlap. The focused checks also run in full discovery. Sessions 01–11 were checked against their handoffs, implementation files and fresh results. The original 237-test inventory had two expected historical failures. The final inventory adds five checkout tests and one separate installed test.

| Target | Assessment | Observed evidence |
| --- | --- | --- |
| 01–04 case accounting and compatibility | Satisfied | 51 focused and 10 reliability tests. All three statuses, limited searches, named inputs, stable exceptions, stateful markers, repeat instability, selection by later ID, terminal, JSON and Markdown. Both Action files required for upload eligibility. |
| 05 v1 protocol | Satisfied | 27 tests plus six shared checks per basic and full reference worker, Python, command, HTTP and each native runtime. Wrong versions, order, identity, duplicate or missing cases, oversized frames, crashes and deadlines rejected. Basic fixture preserved 0 and false in order. |
| 06 engine and Python | Satisfied | Four coordinator and 12 Python adapter tests. Direct discovery, probe planning, imports, isolation, both expectations, legacy workers. Stock-feed branch and exact reports matched. Separate draft bytes matched verified output. Verified with only Git and cp on PATH and without PyYAML. |
| 07 command and configuration | Satisfied | 22 tests including three fixtures, also run separately. Python, Node and C each changed free to paid at 50 with 49 and 51 stable. Preparation, dirty builds, JSON types, signals, time limits, output bounds and child cleanup covered. |
| 08–09 JavaScript and TypeScript | Satisfied | 41 native tests per macOS Node major including 12 proof and eight export checks, also run separately. Edited discovery replayed. Sync, async, throws, rejections, unsupported values, stale emit, clean builds and both choices exercised. |
| 10 HTTP | Satisfied | 21 tests. Six fresh starts for the confirmed sequence, fresh stores, 201 then 200, both discounts 0 to null. ID-only control unchanged. Redirect and proxy listeners untouched. Delayed readiness, bind failure, partial responses, continuous data, SIGINT and cleanup covered. |
| 11 packaging and CLI | Satisfied | Wheel built from sdist, isolated installation, pip check and 24 installed tests per tested combination. Package sources, workers, schema and protocol files compared bytewise, examples and installation tests present in sdist, no node_modules, bytecode or local evidence. |
| Common regression checks | Satisfied | macOS Python 3.12.13 and Node 26 ran 242 tests in 272.57 s. Debian Python 3.12.16 and Node 24 ran 242 in 171.86 s. Zero skips and two expected failures on each, configuration table threshold and threshold assigned inside helper in test_review_engine. Both systems passed all five examples. |
| Public content and local history | Satisfied locally | Public check and diff whitespace check passed. Checksum-verified Gitleaks 8.30.1 on macOS found no leaks in the public export or the 49 commits scanned with `--log-opts=--all`. |
| Hosted CI, hosted Action and artifacts | Unknown | No committed SHA represents this tree. The GitHub Actions runs query for the starting SHA returned zero. No hosted dispatch or artifact delivery was tested. |

The 24 installed checks passed on macOS Python 3.12 with both Node majors, Python 3.11, 3.13 and 3.14 with Node 26, and Debian Python 3.12 with each Node major. The extra macOS Python versions used the same wheel and the distribution test script in separate venvs. Debian Node 26 passed 41 native and six shared checks. Full discovery was limited to the two combinations listed in the matrix.

### Comparable coverage and verification

The validation set counts one review per row and one per command toolchain. Repeats, confirmations, identical copies, regression-suite internals and separate negative controls are excluded. Every report reconciled to its ordered case records. All 67 attempts were comparable across 103 planned cases. There were 54 unchanged and 13 confirmed differences. The first-finding cap left 36 unevaluated. This is partial coverage despite 100% of attempts comparing.

| Review | Comparable / attempted / planned | Base → head | Choice | Base test / head test |
| --- | ---: | --- | --- | --- |
| Installed stock | 6 / 6 / 6 | 0 → false | Base | Pass / fail |
| Refunds | 11 / 11 / 30 | 8000 → 4000 refunded cents | Base | Pass / fail |
| Invoice export | 2 / 2 / 6 | Four deliveries → INV-101 alone | Base | Pass / fail |
| Departure board | 5 / 5 / 6 | F71 and F72 → F72 | Base | Pass / fail |
| Stock feed | 4 / 4 / 6 | 0, Sold out → false, Check availability | Base | Pass / fail |
| Credit split | 21 / 21 / 30 | 999 → 1000 total cents | Head | Fail / pass |
| HTTPX historical replay | 2 / 2 / 3 | Query retained → cleared | Head | Fail / pass |
| JavaScript query | 3 / 3 / 3 | `"?page=2"` → `""` | Base | Pass / fail |
| TypeScript query | 3 / 3 / 3 | Same empty-options change | Base | Pass / fail |
| Shipping commands × 3 | 9 / 9 / 9 | free → paid, status 0 | Evidence only | Export refused |
| HTTP create then read | 1 / 1 / 1 | 201 and 200, 0 → null on both | Evidence only | Export refused |

The [five synthetic controls](replay-examples/README.md) account for 43/43 attempts of 78 planned. All 21 ordinary tests passed per side. The expanded suites failed only at the intended assertion opposite the choice. Both commits, typed findings, regression bytes and aggregate verification agreed with stored results. Fresh branch reviews verified the same drafts. The HTTPX check exercised the exported assertion only. Its historical 1,425-test result was not rerun.

For each of the nine exports, independently recomputed the [canonical ID](../docs/behavior-replay.md#behavior-report-schema), followed the case link, checked Git IDs and decision, and hashed the file. Compared both detailed proofs where retained, including revision, evidence ID, assertion, status, draft SHA-256 and actual value on failure. Python checkout records retain a summary. For those files checked logs and independently reran the exact bytes too.

- For each Python side, extract the exact commit with Git archive and copy in the test. Run pytest with `-c /dev/null --noconftest --assert=plain -p no:cacheprovider` and plugin autoload disabled. The independent check inspected the failing traceback in `pytest_runtest_makereport` for file, function, assertion line and JSON-serialized `observed` and `expected` locals. Seven pairs matched, including numeric zero versus false. HTTPX project pytest settings initially required Trio before collection. The isolated invocation above worked with the example dependencies. That setup error provides no assertion evidence.
- Installed and checkout native reports, verification records and tests matched byte for byte. Independent `node --test regression.test.mjs` on source or fresh ES2022 output passed once on base and failed once on head on both macOS Node majors. Each failure identified line 12, `deepStrictEqual`, actual empty string and expected query. Repeated installed reviews also reproduced the three command reports and the HTTP report byte for byte.

<details>
<summary>Full revision, evidence and file identities</summary>

Each line gives scenario, base SHA, head SHA, choice, evidence ID and file SHA-256. All seven pytest assertion IDs are `test_undertow_regression`. Both node:test IDs are `query.empty base FULL_EVIDENCE_ID`, using the corresponding ID below. The four rows marked with a dash end with the evidence ID and have no file. README commits are timestamped on creation, so a fresh run normally changes the pair. To recreate the recorded stock commits set both Git dates to `2026-12-14 19:21:44 +0300`. Read the Python finding ID with the commit pair.

```text
stock 51a7ecdd63f76086225401118d058a4bda153894 6dd3b5544fdf0d59c6ce0c9a8e251deefbc09b0b base 676a0d7dc7fed484b8b279b4d792d3669a56bece911a73d6dd90cf2de96f185f 6f25d0db6e8e2f557a85b25fdc94a9318dc2ebe020e279f2e1b9210d0e1841c9
credit-split 121fc7115ad4a4e7b9f386988df225f7416caf75 b0b14356da61ddf1524d91575f4a4cdb661ccf9f head c5e86a83e909133b21259395eb99f934c9e032b210294f909dac47a532b68e90 ec451aef5f7e0f19e03c6b21cd67f561972c19b674268ef8585f4af3d9b80964
departure-board 7c05c18f3eb13b4749de259bc46117c8886b7dc8 fc531255f6c7cfa37d63ec1c2a0fcb5daf7cc826 base cb91cdba41603bad3e952c261e384c65a1d00bf57f99663fa35e2aa0eefd4b3e aa40cecb83453be9580f24b0004e2dc84725933dde8b7c1780621a8a729ac30c
httpx 6f9b50990dad9645a6f9dc0e1eb90af0a6474c3b 3f76571d3429497c4ee4ecf5d8bc034b6f765957 head 5d4627d854cdc6d6d5f090787e22e421745a3f7819ab5f3b2664ead3160ef71f 77538649f42a0666a9081c76b7a68f54137d6cddce06d3cdb65f5af82033afe3
invoice-export c05ee849f68c9d074f96d72b614705783e53cd29 4de32ed3c8501a768f2de598b690dd26a5cec3f4 base e28f6e6cef12758f58efa7b1048b06dd8aaf9c37add59659de517f6d222fe610 dfee6e22d909a762c8302a0a614ddd8d9c3939803f098341d915bb4ef77231ce
refunds d997cf89afd6ada17dafa4fc75ca661eb5176dea cb9d98f7405812aa385b886b1a7482dbd131436b base 38fa250a848899b94c5267abb201ae0cfa20fddfd5729ba71f83e3971cb31709 74faa56d39a3d66c858246f29a6721fa9e6aff34780e9bf9dcd2a1bede8e2036
stock-feed 293d807ef6584228490e7ac3b26c908bfe5fbad4 53146ce775b1ffdb811b1460387d5f12d70ea3d5 base e1833d2ad50454c782c2b43046fafa8d1c635322f1b39e209c8f8da4cc8d9056 f3bf668bfa03265768cfff919d6549da393ea621266330f6e2100092575be089
python d71e74bc23ddd3b24ed4529337f5244398ba67ce 79e0a019430d2e0d623d8db25ab6fe1076aecaa2 - ae3b2ddb4c0f9f563f0b899d512f7044eef60bb11dfa4c769ec7032b0618d16c
node f8544d0b43b999e3f7840d15272ffe64fc8727ab ae30691fadfdd9b008690321a61da9bdd24cf0f9 - 1bd20e7fe0be5fc2fd4b8eca0611f18402cad72ec13f591eb569effc61bb5283
c bc7bcaf0381d1ffe2a27e52edd2c8d248aab8fdc 82dec9ad3d2eec0756798afd7048d9a4ed5aa0cc - 2df5d6e3e10c1665d45efd746d8c1ae9d7e624acd7839098579ddcdd69633a2e
http 8c174cc83e1aa905b57d01ab60c4984c40ea155c 4f39fc28ae07ac4f2d32962a803b6c55cf365ccb - d0149957529ba362bc17a60fd49b01c5b78f163e5d286f57dd0f3bb5cb0d0bcf
javascript fd08bf657d78eb7711a21df094988d22ad91914f 364986dd64cd371c38582e17656bd3d7337659e1 base a17d57cc0a5abc3300a33379dcc004c414e8ffe00add8fa712382343d52b1f07 c39ad2f04f1e3036e100a77a43d8e5cd2ad741bbf00f87b2b69c3d9b591c436c
typescript ee0a15ee0ae2242e78d5adee5be324d70e6a80f5 9fa1a2fac991abc01c79ac4079af24a1a0378308 base 3081b8e9346ff6999919d2642ef91297ddccba6ee5080305444779f7bb12ddfa 75b42c49400e8ffa3d9ec627f8d05b41c73ae3394cac09dd58a1ad85b4b23a74
```
</details>

### Unavailable comparisons and negative controls

- In the README shop, append the following to the generated probe **before a fresh review**. Repeat review with the same limit and a new output. Export its ID `295dca3a1b899f3e5eb4d9d34dac6c8302dd5b8da231a20a8174955ae6088913` with `--expect base` to another fresh directory. The same 0 to false observation led to base pass, head unavailable, exit 1, verified false and no test. The unrelated setup assertion could never stand in for the generated assertion.

```python
def setup_function():
    if _target(0) is False:
        raise AssertionError("unrelated setup")
```

- The [reliability matrix](../CONTRIBUTING.md#replay-reliability-matrix) compared 3/4 with an unsupported return, 1/2 with an unconfirmed marker-dependent change and 0/1 with unsupported output only. A failed batch had zero attempts and null percentage. Unavailable cases remain in planned totals. Interrupted HTTP and command fixture checks found no surviving service or helper in scope. A failed second HTTP request discarded the first observation.
- Stale probes, moved refs, changed configuration, renamed cases, wrong full IDs, ambiguous selection, changed drafts, and false in place of recorded zero prevented export. Native controls include unrelated failures, skip, extra tests, missing modules, late errors and failed builds. Interactive selection, blank input, explicit skip, noninteractive review, both expectations, draft-only output and existing destinations are covered by [installed](../tests/installed_cli.py), [branch](../tests/test_behavior_replay.py) and [native](../tests/test_javascript_export.py) checks.

## Compatibility and migration

| Boundary | Assessment | Result |
| --- | --- | --- |
| Package 0.10.0 and installed review receipt v1 | Satisfied | Help and version from the wheel, all four commands outside the checkout. Receipt checks exact report bytes, ordered effective settings and pair. Reuse overrides and repeat explicit refs and paths. |
| Protocol v1 | Satisfied | Closed request and response, capability negotiation and separate proofs. Probe and native workers support all four operations. Direct Python discovery offers discovery and execution. Command and HTTP offer execution only. |
| Configuration v1 | Satisfied | Draft 2020-12 and runtime fixtures passed for the four adapters. Each guide configuration ran. YAML duplicate keys, aliases, lossy numbers and invalid overrides have additional reader checks. |
| Reports | Satisfied | Python writes v2. Draft and comment readers cover v1 and v2, unknown versions rejected. Stored v1 HTTPX draft regenerated identically. Missing historical coverage remains unknown. Native, command and HTTP use their separate v1 formats. A historical report without a receipt needs its original reader. |
| Action and CI | Satisfied locally, hosted unknown | Inspected [CI](../.github/workflows/ci.yml), [composite step](../actions/behavior-replay/action.yml), [manual example](../docs/examples/behavior-replay.yml) and [pilot](../.github/workflows/pytest-export-pilot.yml). Local step checks covered all statuses and incomplete pairs. The example pins an older v1 producer. A reviewed published revision is needed for external v2 use. |

The [README](../README.md), [installation and troubleshooting](../docs/installation.md), [architecture](../docs/architecture.md), [adapter contract](../docs/adapters.md) and replay guides were compared with command output and source. Checked help for init, doctor, review, export, discover.py, review.py, write_test.py, command.py, javascript.py and http_replay.py. Legacy run_cases.py and verify_test.py remain positional workers. The installed command requires a working tree. A bare history works in the checkout walkthrough. Only configured Python probes support Python test export. A saved pytest file needs pytest and the target dependencies. The checkout exporter additionally needs jsonschema. Corrected the README and clarified unavailable cases and archive requirements.

## Defects reproduced and fixed

Each regression check failed before repair. Each named test or command passed its rejection or positive control after repair. The final runs used the resulting files.

| Severity and reproduction | Observed failure | Stabilization |
| --- | --- | --- |
| High · [branch replay](../tests/test_behavior_replay.py), `-k local_git_replacement` | Replacing the head blob with the base blob through git replace hid a typed change under the original head SHA. | Disable replacement objects for Git operations. The head now returns false. |
| High · same suite, `-k exact_discovery_requires` | Passing an annotated tag object ID as exact head attributed the commit's output to the tag. | Check the commit ID in the Git archive header before extraction. Exact discovery refuses the tag ID. Branch review still resolves tags to commits. |
| High · same suite, `-k draft_changed` | A probe teardown rewrote the head test file yet the checkout saved a verified test. | Verify regular file, size and exact bytes after pytest before issuing proof. Head is now unavailable. |
| Medium · [installed native export](../tests/installed_cli.py), `-k checks_report_version` | With recomputed receipt checksum, a boolean report version or an input changed from false to 0 in the case record still yielded a draft. | Require integer native version, check case and scenario digests and both revisions against the planned inputs. Both drafts refused. |
| Medium · [command checkout](../tests/test_command_replay.py), `-k invalid_settings` | Invalid compare.stdout echoed the supplied value on stderr. | Show the property and schema constraint without the rejected value. |
| Medium · Debian Python 3.11.2 without tarfile.data_filter | Exact discovery on one valid commit supplied twice raised TypeError at extraction. | Check filter support and give an upgrade diagnostic on exit 1. Documented prerequisite. This build remains unsupported for replay. |
| Low · [native help](../tests/test_javascript_config.py), `-k checkout_help` | JavaScript help described a preparation step unavailable to this adapter. | Help now identifies invocation or test-run time. |

## Security and operational limits

Use [trusted code and disposable infrastructure](../SECURITY.md). Both commits, preparation, probes, services and tests execute with user permissions. Archives respect export-ignore and export-subst. Confirmation resets project files between calls. Python batch cases can share state. Detached children, forced kills, global caches, external writes and network activity remain outside cleanup guarantees. The HTTP client uses a reserved IPv4 loopback listener and rejects redirects. Service code can still contact other destinations.

Use read-only jobs without secrets or persisted checkout credentials. Keep comment publication separate. Public checks, output bounds and removal of command arguments, environment or HTTP payloads cannot prevent disclosure through case names, selected outputs, test source, probes or checkout pytest logs. Digests of guessable data provide little privacy. Local evidence checksums do not authenticate authors. The post-run file check cannot attest to arbitrary runtime behavior. Review generated tests and run the ordinary suite before adoption.

## Adoption evidence

### External pilot

**Unknown.** The [prospective protocol](maintainer-replay-pilot.md) has an empty table. A read-only check of [public issues and PRs](https://github.com/alpercandemir/undertow/issues?q=is%3Aissue) on December 14 found 21 PRs and no opt-in issue. No private data was sought. The observable denominator is zero enrolled projects and zero eligible reviews recorded. There are no linked changes of action and no voluntary requests documented. There is no rate to estimate. No slots have a recorded unavailable run or missing assessment. All ten intended observations remain outstanding. Setup, review and upkeep minutes, reviewer intent, actual follow-through and repeat demand are unknown.

### Internal exporter pilot

**Unknown.** The [live log](pytest-export-pilot.md#live-cases) has 0/10 entries. The only PR after #20 was [#21](https://github.com/alpercandemir/undertow/pull/21/files). Neither qualifying file changed. There are zero qualifying slots observed, no linked actions, no recorded unavailable cases and no missing assessments among enrolled slots. Hands-on review and maintenance times are unknown.

The [manual run](https://github.com/alpercandemir/undertow/actions/runs/45578614377), unchanged comparison and seeded equality defect are calibration. The recorded initial setup interval was at least 102 seconds (1.7 minutes), excluding design and later verification. Rechecked the registered probe SHA-256 `7d0d2d9a8a95170cbe7d2f4fe878307d1f5a3db6f0aeddb65abf796d32f6d075` and ran the unchanged engine at `7f304ffb2087ee5c5db87ee3ed599f5b0c66e28e` against a temporary Git snapshot of the local candidate with jsonschema installed. Result was no observed difference. No live slot was consumed. Keep the pin, probe and original qualifying paths fixed even though runtime logic moved to src.

### Retrospective and synthetic evidence

The [known-label trial](benchmark.md#runtime-product-value-after-passing-tests) covered 20 historical pairs and one supplemental regression. Default discovery supplied 0/21 comparable results. Four reused probes supplied 21/21 comparable results across 41 probe runs, five differences and one additional material observation beyond the PR and tests. [HTTPX #3364](https://github.com/encode/httpx/pull/3364) and the [later upstream assertion](https://github.com/encode/httpx/pull/3440) illustrate compatibility follow-through. There is no evidence that replay caused that upstream decision. The five designed examples above exercise verification. Neither group measures prospective adoption.

## Roadmap decisions

| Target | Assessment | Basis |
| --- | --- | --- |
| Two external projects and ten reviews | Unknown | 0/2 projects and 0/10 reviews on record. Enrollment is incomplete. |
| Two linked action changes | Unknown | Zero documented instances across zero assessed reviews. |
| One voluntary repeat requester | Unknown | No enrolled maintainer has a recorded opportunity. |
| First comparison under five minutes | Satisfied for scripted setup | 8.179 seconds with prerequisites already available. Human newcomer time remains unknown. |
| Native Python and JS/TS plus three command ecosystems | Satisfied | Native choices verified. All three shipping projects compared through commands. |
| Every attempt accounted for and every selected export supported | Satisfied for this set | 67/67 comparable attempts, 36 additional planned cases explicitly unevaluated and 9/9 independently verified pairs. See the separate unavailable controls. |
| Replay on the tested unpatched Python 3.11.2 build | Failed | Missing filtered extraction. Required upgrade now diagnosed. Current 3.11.15 passed the installed suite. |

## Remaining risks and next decisions

1. **High · release reproducibility.** Keep the candidate local until reviewed. Before reconsidering release, preserve the exact implementation in a reviewed commit, compare its file manifest, run the [hosted matrix](../.github/workflows/ci.yml) on that commit and check actual summaries and artifact contents on a trusted comparison. The five-minute job budgets deserve observation. Local ARM timings do not establish Ubuntu hosted runtime. x86-64, other distributions, Windows and unlisted version combinations remain unverified.
2. **High · product confidence.** Enroll two Python maintainers, each with a versioned probe and qualifying paths before selecting reviews. Keep the next five trusted green qualifying PRs per project in order, including missed slots. Capture intent first, links and actual decisions afterward, unavailable runs, missing assessments, who initiated repeats and all three time costs. Revisit adoption after ten slots and both maintainers' feedback. Look for two distinct linked changes and one voluntary repeat requester. Missing data stays visible even if thresholds are met.
3. **Medium · operational fit.** Observe an independent newcomer starting from prerequisites, including time spent understanding the dirty-tree message, choosing cases and verifying outcomes. Check project dependencies, archive attributes and clean builds before wider use. Doctor cannot predict all imports. The two historical source-review expected failures remain outside replay. Large batches, external state and abbreviated discovery can leave gaps.
4. **Separate future decisions.** Consider Java or Kotlin only when prospective feedback shows native demand beyond command replay. Consider recurring PR checks only after measured value and cost justify them on specific paths. At ten internal cases, two linked changes justify asking the owner about automation, one supports on-demand use and zero closes that pilot without a recurring check. No recurring invocation or release was enabled.

**Recommendation · Delay v1.0.** Continue trusted on-demand evaluations. Reassess technical readiness against the reviewed commit and product confidence against prospective outcomes independently. Even favorable results require a separate release decision.
