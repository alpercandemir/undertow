# Undertow medium-severity audit fixes · 2026-12-14

This follow-up covers M1–M4 from the [independent audit](audit-2026-12-14.md). The three [high-severity fixes](audit-fixes-2026-12-14.md) remain in place. The low-severity findings and product adoption decision remain open.

## Candidate

The starting checkout was clean at `6b868f0bd14c1414a01f1c25d2c670c689dc18e3` on `codex/readme-first-review`. During the work, the checkout advanced to `main` at `ca105fd451a16b4cdcc99bef829bd69617befb75` with a separate README-only change. That README is included unchanged in the builds and walkthroughs. The review range relative to the latter base covers 15 paths plus this report.

Use the [Session 12 manifest procedure](readiness-2026-12-14.md#candidate-identity) with the diff relative to `ca105fd451a16b4cdcc99bef829bd69617befb75` and exclude this file in addition to the three original exclusions. The two previous audit reports are included. The working tree and disposable macOS and Debian copies agreed.

| Scope | Files | SHA-256 |
| --- | ---: | --- |
| All included files | 421 | `9931675040c10550dec6d2a74d98d427d756567cf7ec1f69a2cb683b23c1b4d2` |
| Included changes | 14 | `bdfb263789392f59c0162c8b4fb5d92fa5d5f40b60553963f8ebafb132f07405` |

## Failing controls and fixes

**M1 · Wire numbers.** The new `wire_numbers` test in [test_adapter_contract.py](../tests/test_adapter_contract.py) failed on all six execution and proof combinations of `1e-500`, `0.10000000000000001` and `1e400`. The [protocol reader](../src/undertow/protocol.py) now shares the decimal round-trip check with command configuration and output parsing. Ordinary decimals, the minimum positive subnormal, integer and float zero and boolean false retain their JSON distinctions. A separate subprocess check sent raw `1e-500` against `0.0` and then as the actual value of a synthetic failure proof. The old coordinator reported unchanged and saved a verified test. The new one reported unavailable for both and saved nothing.

**M2 · Request validation.** The same suite directly launched Python, command, HTTP and JavaScript workers. Only Python accepted a missing timeout, extra parameter, duplicate key and oversized file or dispatched an unknown operation. Now all four reject those frames before dispatch and accept a valid handshake. The [Python worker](../src/undertow/python/worker.py) uses the shared bounded reader and v1 validator. In [test_python_adapter.py](../tests/test_python_adapter.py), duplicate case IDs previously reached a target import. Now neither duplicate IDs nor a lossy case input reach the target. A valid batch does. Legacy positional entry points still pass.

**M3 · HTTP completeness.** A real loopback service reproduced bad chunk delimiters, incomplete trailers and a false readiness success. The [HTTP client](../src/undertow/http/client.py) now requires CRLF framing, exact chunk lengths and a terminated trailer section before exposing any result. [Service tests](../tests/test_http_adapter.py) cover JSON, status-only, valid multiple chunks, trailers and size limits. The [checkout test](../tests/test_http_replay.py) previously confirmed a first-step difference despite an incomplete second response. It now returns unavailable with zero comparable cases and no finding. The client rejects chunk extensions as unsupported. The [HTTP guide](../docs/http-replay.md) describes this compatibility limit.

**M4 · CI budget.** A timing check read the actual [workflow](../.github/workflows/ci.yml), verified full history, discovery, examples and both native lanes, then compared the source job budget with the recorded Linux workloads. The old 300 s budget failed at 375.63 s and 419.82 s. The source job now allows 720 s. Other jobs, test commands, permissions and action pins are unchanged. To repeat, time the source job's two shell steps together in a fresh checkout without adapter dependencies, using Node 24, Python 3.12 and a new `RUNNER_TEMP`. Compare the total with `jobs.action-source.timeout-minutes` multiplied by 60. CI enforces the deadline on each run.

| Source job control | Discovery | Examples | Total including setup | Time left |
| --- | ---: | ---: | ---: | ---: |
| macOS | 275.52 s | 11.35 s | 290.19 s | 429.81 s |
| Debian | 490.80 s | 25.58 s | 523.70 s | 196.30 s |

Both source controls ran 252 tests with nine optional TypeScript skips and two expected failures. The dedicated native runs included the compiler and skipped none. These are local measurements under concurrent load. Inspect the hosted run for the pushed revision, including which skipped tests ran in each native job.

The longest local native container run, including setup, took 271.44 s of its 300 s budget. Check that both native jobs still complete without skips when the hosted runner image changes.

## Validation

Ran the [common checks](../AGENTS.md#checks-from-the-repository-root), [adapter and installation matrix](../CONTRIBUTING.md) and [reference comparisons](readiness-2026-12-14.md#comparable-coverage-and-verification). Counts overlap. Main environments used pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, npm 11.19.1 and locked TypeScript 5.9.3. Debian ran as a non-root user in a separate Linux container on the same ARM host with independent dependencies and Git history.

| Platform | Node | Full discovery | Native contract + suite | Installed CLI |
| --- | --- | --- | --- | --- |
| macOS 27.2.1 arm64 · Python 3.12.13 | 26.9.0 | 252 in 335.33 s | 6 + 42 | 26 |
| macOS · Python 3.12.13 | 24.22.3 | Source control above | 6 + 42 | 26 |
| Debian 12.15 aarch64 · Python 3.12.16 | 24.22.3 | 252 in 514.88 s | 6 + 42 | 26 |
| Debian · Python 3.12.16 | 26.9.0 | No second discovery | 6 + 42 | 26 |

- Fully provisioned suites had zero skips and no unexpected failures. The two expected failures were `test_configuration_table_threshold` and `test_threshold_assigned_inside_helper` in the historical source-review suite.
- Separate macOS checks passed behavior replay 53, reliability 10, adapter contract 29, coordinator 5, Python adapter 13, command 22 including all three fixtures, and HTTP 24. Both adapter-guide examples worked. The basic and full fixtures, Python, command and HTTP each passed six shared checks.
- Each main macOS Node version also passed the 12 proof and nine export tests separately. Node 24.0.0 and 26.0.0 each passed six shared and nine export checks. Python 3.11.15, 3.13.15 and 3.14.7 each passed 26 installed tests and all five new regression methods. Debian Python 3.11.2 lacking `tarfile.data_filter` correctly exited 1 with upgrade guidance.
- The five frozen examples reproduced the saved verification results and 21 existing tests passed per revision. Both README walkthroughs, the exact-SHA stock-feed comparison, draft equivalence, Python-only replay without YAML, historical HTTPX draft and six frozen pilot inputs passed. Only the HTTPX example was replayed here. Its 1,425-test figure remains historical.
- All 13 reference comparisons matched revision pairs, finding IDs and case counts. Of 103 planned cases, 67 were attempted and comparable, 54 unchanged and 13 confirmed differences. The other 36 remained unevaluated. All nine test files matched the recorded hashes. Independent execution against fresh archives confirmed each chosen pass and the opposite assertion failure with the recorded value. Both Node majors ran the native pairs. The four command and HTTP reviews refused export.
- The rebuilt source archive and wheel matched all 48 package payload files. SHA-256 for the 72-entry archive was `7dd856280fd5dfc5c7bb1fb701fd426fe06a9b39887175c382bba697c1ec49d5` and for the 53-entry wheel was `a71be4047c427985c811a55fd3f1f9437cd4be0463ced79cf21230a3dd1d23a8`. Public-content and whitespace checks passed. Checksum-verified Gitleaks 8.30.1 found no matches in the export or available history.

The first extra installation attempt ran npm with an absolute prefix from outside the installed package and hit a lockfile error. Running `npm ci` from the installed adapter directory as documented succeeded without a lockfile change. The old-Python negative control used a 3.11 dependency wheel after an initial 3.12 wheel failed to import.

**Next decision.** Review the hosted results, handle L1–L3 separately and inspect a trusted hosted Action artifact before reconsidering release. These synthetic and historical checks add zero prospective reviews. The adoption decision remains independent.
