# Undertow audit fixes · 2026-12-14

This follow-up covers H1–H3 in the [independent audit](audit-2026-12-14.md). The three failures reproduced before the fixes. The regression tests now pass. The [original readiness assessment](readiness-2026-12-14.md) and audit are unchanged.

## Candidate

Started on local `main` at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f`, one commit ahead of `origin/main`. The audited tree already had 39 modified and 103 untracked files, including the audit, with nothing staged. All 422 starting files remain present. The fixes and guides touch 19 of those paths. The other 403 match byte for byte. The additions are [ADR 0010](../docs/adr/0010-ordered-input-identity.md) and this handoff.

The [Session 12 procedure](readiness-2026-12-14.md#candidate-identity) uses the starting revision above for the changed set. Keep its three exclusions and also exclude both dated audit reports. For reproduction on a clean commit, substitute `git diff e5d4f740039a72fdeee4c5b4673ad3dbc410f66f --name-only -z` for the diff against HEAD. Compare the snapshot immediately before H1 with the aggregate after H3. macOS and Debian produced the same fixed manifests.

| Scope | Audited | Fixed |
| --- | --- | --- |
| All | 418 · `204bc683bf62447d7a6ece3739cf3577a8b9c6da86e79783172e7b247fdda8bc` | 419 · `4877eafa968ac1bb2dcc0cea4a67c87e82cef5aa4893df65258f92631ee6cf4e` |
| Changed or untracked | 138 · `fff10bda81bb9f866f13eb373df6a54824855a15cd20424b75d3e21c7597d9a6` | 139 · `6954fd22b05624c6e40d2f9fbe5775be73456d36e55048f9da05707139a96c11` |

The audited snapshot is `302e387e2de186f5fbf0e99cb07729149c86ee79`. Review H1 at `aadb5d4`, H2 at `dd41a74` and H3 at `6e17e3610dc42b008be6f184f58a3b36db1e2146`. The subsequent handoff changes only the roadmap and this report.

## Regressions first

Each control failed at its review or export boundary before the corresponding change. Run the [common checks](../AGENTS.md#checks-from-the-repository-root) and [native and installed checks](../CONTRIBUTING.md) to include all seven new test methods.

- **H1 · Pytest proof.** In `tests/test_behavior_replay.py`, `observation_before_teardown` exposed both a false verification and a rejected valid proof when cleanup swapped nested `0` and `false`. The [verifier](../src/undertow/python/verification.py) serializes the assertion observation during the call hook. Both directions pass. The original installed cart example now records `{"temporary":true}`, reports head unavailable and saves no test. Failed teardown, unrelated errors and a rewritten draft still disqualify a proof.
- **H2 · Revision isolation.** In the same suite, `execution_directory` produced a finding for `Path.cwd().name` on equal and distinct commits. Both now report one unchanged case. The [coordinator](../src/undertow/coordinator.py) gives each call a fresh parent and the same `project` basename. In `tests/test_coordinator.py`, `divergent_observations` previously confirmed a forced difference between copies of one SHA. It now reports an unconfirmed case, no findings and an unavailable comparison.
- **H3 · Input identity.** In `tests/installed_cli.py`, `nested_argument_order` previously produced a draft and a verified test after a nested key swap. A fresh review of the edited call found no difference. Both stale exports now fail before writing output. Restoring the reviewed order permits verification. A conflicting case record is refused even with a refreshed file checksum. In `tests/test_javascript_export.py`, `reordered_arguments` now rejects an obsolete selection even when outputs match.
- **H3 · HTTP cross-check.** `request_identity_preserves` in `tests/test_http_replay.py` and `http_receipt_binds` in the installed suite exposed identical hashes after a JSON key swap. The public input digest, finding ID and configuration digest now distinguish the two requests. Request data stays out of evidence.

[Input identity](../src/undertow/reports.py) now binds nested key order at review, selection, [receipt validation](../src/undertow/evidence.py) and native generation. Return-object comparison is unchanged. The pre-fix CLI supplied historical reviews for both paths. An unambiguous review still supports draft and verified export. **Rerun a JavaScript or TypeScript review containing any multi-key argument object before export** if the review predates these fixes. The old receipt cannot prove order. The report and adapter schema versions are unchanged.

## Validation

Used disposable copies with Git history, pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, npm 11.19.1 and locked TypeScript 5.9.3. Linux ran as a non-root user with separate tools and dependencies on the same physical ARM host. Counts overlap. Times are elapsed seconds under concurrent load.

| System and Python | Node | Full discovery | Native contract + suite | Installed CLI |
| --- | --- | --- | --- | --- |
| macOS 27.2.1 arm64 · 3.12.13 | 26.9.0 | 247 in 291.58 s | 6 + 42 | 26 |
| macOS · 3.12.13 | 24.22.3 | CI control below | 6 + 42 | 26 |
| Debian 12.15 aarch64 · 3.12.16 | 24.22.3 | 247 in 426.14 s | 6 + 42 | 26 |
| Debian · 3.12.16 | 26.9.0 | No second discovery | 6 + 42 | 26 |

Both fully provisioned suites had zero skips and only the two historical expected failures in `tests/test_review_engine.py`, `test_configuration_table_threshold` and `test_threshold_assigned_inside_helper`. No unexpected failures.

- Separate macOS runs passed Python behavior 53, reliability 10, protocol 27, coordinator 5, Python adapter 12, command 22 including the three fixtures, and HTTP 22. Both reference adapters, Python, command and HTTP each passed the six shared checks. Both adapter guide examples worked.
- Both main Node versions passed separate 12-test native proof and nine-test export subsets on macOS. Node 24.0.0 and 26.0.0 each passed six shared and nine export checks. Python 3.11.15, 3.13.15 and 3.14.7 each passed 26 installed tests on Node 26.9.0. Debian Python 3.11.2 without `tarfile.data_filter` exited 1 with the expected upgrade guidance.
- The installed README quickstart reached verified export. The five frozen examples matched the saved verification results on each platform, with 21 existing tests passing per revision. The stock-feed migration comparison, Python-only replay without PyYAML, historical HTTPX draft and six frozen pilot probe inputs passed. The HTTPX check exercised the saved case only.
- All 13 [reference comparisons](readiness-2026-12-14.md) matched their revision pairs, IDs and dispositions. Of 103 planned cases, 67 were attempted and comparable, 54 unchanged, 13 confirmed differences and 36 unevaluated. All nine test files matched the saved hashes. Independent execution on fresh archives confirmed the chosen pass and opposite assertion with the recorded observation for seven Python pairs and both native pairs. Both Node majors ran the latter. Command and HTTP refused export as expected.
- `python3 -m build` with build 1.6.1 and Hatchling 1.33.0 built the wheel from the source archive. Runtime payloads matched the checkout. SHA-256 for the 72-entry sdist was `9f4dc71d482f25c4772deceee7c1f9e338a7b1f120ad4bf26d1fae8120f8f8ac` and for the 53-entry wheel was `f12d21fcc7b658b0cb21c92e01cf9ad08298298422bd98584405b2c358d600ac`.
- Public-content and whitespace checks passed. Checksum-verified Gitleaks 8.30.1 found no matches in the public export or available Git history.

## Remaining decisions

The [CI](../.github/workflows/ci.yml) discovery control without the locked compiler ran 247 tests with nine explained TypeScript skips and the same two expected failures on each platform. On macOS discovery took 232.94 s and the full local sequence took 245.13 s. On Debian discovery took 399.28 s and examples 20.54 s. This exceeded the 300 s job limit locally. Inspect the hosted jobs for the exact pushed SHA. The native jobs remain necessary.

H1–H3 meet the audit's local pre-commit criteria. The four medium and three low findings remain open, including numeric fidelity, worker validation, incomplete HTTP responses and CI timing. Keep the release decision on hold pending that work and hosted evidence. These checks add zero prospective maintainer reviews or adoption outcomes.
