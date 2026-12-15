# Replay a local HTTP service

> **Adapter reference.** Teams use the [GitHub Actions PR check](pull-requests.md). The commands below are for contributors reproducing or debugging a comparison.

An order still returns 201 Created, but its discount changed from numeric zero to JSON null. Does the client treat those values differently? Replay the order against two commits, ignoring only the generated request ID. A reviewer decides which behavior to keep.

Use Linux or macOS, Git with both revisions, Python 3.11+ and a trusted service that can accept a listening socket. The [order example](../examples/http-replay/) uses the Python standard library. No running server, database, credentials or external network is needed. Review the scenario and both revisions first. Use synthetic fixtures and public outputs in a disposable environment. Read [Security](../SECURITY.md) before running project code.

## Installed example

With the [installed command](installation.md) active, create the example commits below. From the project root run these commands against HEAD and its parent. The checkout commands below remain available from the Undertow source root.

```sh
cd "$repo"
undertow doctor
undertow review --output .undertow/example
```

This adapter supplies replay evidence only.

## Try the example

Run from the Undertow checkout with the [Python environment](../AGENTS.md#checks-from-the-repository-root) active. Replay needs jsonschema 4.25.1 and PyYAML 6.0.3.

```sh
demo=$(mktemp -d)
repo="$demo/project"
cp -R examples/http-replay "$repo"
(
  cd "$repo"
  export GIT_AUTHOR_DATE=2000-01-01T00:00:00Z GIT_COMMITTER_DATE=2000-01-01T00:00:00Z
  git init -q --template= --object-format=sha1
  git config user.name Demo
  git config user.email demo@example.invalid
  git add orders.py undertow.yml
  git commit -qm zero
  python3 - <<'PY'
from pathlib import Path
source = Path("orders.py")
source.write_text(source.read_text().replace('"discount": 0', '"discount": None'))
PY
  git commit -qam null
)
python3 -IB actions/behavior-replay/http_replay.py \
  --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/create"
cat "$demo/create/report.json"
```

Look for one `confirmed_difference`. The ordered responses under `observation.returned` contain status 201 and `{"discount":0}` on base, then status 201 and `{"discount":null}` on head. The ID disappears before repeats. Without the ignore rule a fresh ID makes this case unstable.

Now retrieve the order. Append a second step to the same case in the reviewed file, leaving both commits intact.

```sh
cat >> "$repo/undertow.yml" <<'YAML'
    - method: GET
      path: /orders/1
      response:
        headers: [Content-Type]
        body: json
        fields: [discount]
YAML
for run in read repeat; do
  python3 -IB actions/behavior-replay/http_replay.py \
    --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/$run"
done
cmp "$demo/read/report.json" "$demo/repeat/report.json"
```

Expect one case, one finding and two responses on each side. The read returns 200 with the discount stored by the create step. Both full runs should have the same evidence ID. The shorter create-only case has a different ID.

## Configure undertow.yml

```yaml
version: 1
name: orders
http:
  start: [python3, ./orders.py]
  ready: /ready
  startup_ms: 2000
timeout_ms: 2000
repeats: 2
cases:
  create:
    - method: POST
      path: /orders
      json: {sku: tea}
      response:
        body: json
        ignore_json: [request_id]
```

The [schema](../schema/undertow-v1.schema.json) and [common YAML rules](command-replay.md#configure-one-scenario) apply. Choose only the `http` adapter in this file. The checkout validates the target working tree's file or an explicit `--config` path once before calling Git. Use `--against` for the reference and `--head` for the candidate (default HEAD). Replay compares their single merge base with the exact candidate. The target may have uncommitted edits. Only the reviewed configuration can come from those edits.

| Setting | Meaning |
| --- | --- |
| `prepare` | Optional top-level list of up to eight argument arrays. Run in order in each fresh archive copy before copying it for individual cases. Use [command path rules](command-replay.md#arguments-and-execution) and build inside the snapshot. |
| `http.start` | Required literal argument array with at least one explicit regular project file such as `./orders.py`. No shell, input substitution or custom environment. Use a trusted PATH tool or local executable. |
| `http.ready` | Required path. GET must return 200. Other ordinary statuses retry after 20 ms. Use a side-effect-free probe. |
| `http.startup_ms` | Readiness budget per launch, 1–8000 ms, default 2000. |
| `timeout_ms` | Per preparation step and per scenario request, 1–8000 ms, default 2000. Includes reading the response even when bytes keep arriving. |
| `cases` | 1–40 named lists, each containing 1–8 ordered steps. Each list counts once. |
| `method`, `path` | Required per step. GET, POST, PUT, PATCH or DELETE. Paths start with one slash. Use `/` or nonempty slash-separated segments of ASCII letters, digits, underscore, hyphen, tilde and interior or final dots. Maximum 1024 characters. URLs, query strings, fragments, escapes and dot segments are unsupported. |
| `json` | Optional inline JSON request value, including explicit null. Omitting the key sends no payload. Requests use application/json and separate connections. No cookies, credentials, proxy settings or custom request headers. |
| `repeats`, `max_findings` | 2–5 runs per side (default 2), 1–40 findings (default 40). Explicit `--repeats`, `--max-findings` and `--timeout-ms` override valid file values. |

### Select public response fields

Every step compares status, including application errors such as 404 and 500. Without `response`, only status counts. Configure each step separately.

- `headers: [Content-Type, X-Mode]` selects up to 16 names. Names compare case-insensitively. Evidence uses lowercase keys and ordered lists of values. An absent header yields an empty list. Names containing cookie, auth, token, key or secret are rejected.
- `body: text` compares exact UTF-8, preserving spaces and newlines. `body: json` compares a complete JSON value. Object order does not matter. Array order, missing fields, null, false, 0 and 0.0 remain distinct. Duplicate JSON keys and unsupported numbers invalidate a response.
- With JSON, `fields: [discount]` retains just the named top-level properties of an object. A missing field remains absent. Alternatively `ignore_json: [request_id]` drops those exact scalar properties, leaving nested names intact. A rule that would discard an object, array or every field makes the case unavailable. Use 1–8 unique names starting with a letter or underscore, followed by letters, digits, underscores or hyphens, up to 80 ASCII characters. No wildcards or paths.

## Service lifetime and evidence

Undertow binds and listens on 127.0.0.1 with a kernel-assigned port. Adopt the already listening descriptor in `UNDERTOW_FD` as in [orders.py](../examples/http-replay/orders.py). Keep the service in the foreground. Store mutable fixtures in the empty directory `UNDERTOW_STATE`. The service also receives PATH, LC_ALL, HOME and TMPDIR. Every case gets a new process group, project copy, home, temporary directory, fixture directory and listener. Steps share service state within the case. Each repeat and each isolated confirmation prepares a fresh copy from the selected commit.

The client connects directly to the reserved socket and rejects redirects, including during readiness. It has no configurable host. All steps must complete. An infrastructure failure discards partial responses. An adapter call has at most eight seconds including copying and preparation, with 250 ms reserved by the worker for cleanup and the reply. Replay has 45 seconds overall. Normal completion, errors, timeouts and handled interruptions kill the service group, wait for the direct child and remove temporary state. These measures cannot contain detached processes, a forced kill of Undertow or external writes and requests by project code.

Use a fresh `--output` directory. HTTP report version 1 (`kind: http`) is independent of configuration and protocol versions. Inspect `report.json` and `summary.md` for both commit IDs, [coverage and case dispositions](behavior-replay.md#coverage), ordered response rules and confirmed observations. Service logs, arguments, paths and request payloads stay out of the evidence. **Selected responses are public**, including any echoed data. Use only shareable names, inputs and outputs. Hashes can reveal guessable inputs. Keep the reviewed configuration privately for reproduction.

The scenario records its name and the canonical SHA-256 of its v1 definition. Each case has its ID and the hash of `{"steps": [...]}` with [JSON request key order](adr/0010-ordered-input-identity.md) included for multi-key objects. Each finding hashes its saved fields excluding `evidence_id`, including those identities, both exact commits and observations, using [canonical JSON](behavior-replay.md#behavior-report-schema). Reuse the same commits, settings and tools to repeat a review. Exit 0 means a finding or a comparable run without a target diagnostic, 1 means unavailable and 2 means invalid usage or configuration. HTTP replay has no test export.

Chunked HTTP/1 responses require hexadecimal sizes, CRLF delimiters, a zero-sized final chunk and a complete trailer section ending in a blank line. This applies to readiness and status-only requests too. The client bounds chunk size lines and trailers together to 64 KiB, separately from the 64 KiB decoded body. It discards trailers and marks chunk extensions unsupported. An incomplete step makes the whole sequence unavailable.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Invalid configuration | Check the indicated setting against the schema. Use a local path for both readiness and requests. Supply the correct checkout script. |
| Preparation step or executable failed | Check the tool on PATH, executable permissions and committed sources on the affected side. Inspect build output separately in a disposable tree. |
| Cannot allocate or bind loopback port | Check local socket permissions and available descriptors and ports. No fixed port is required. |
| Exited before readiness | Check dependencies and adoption of the inherited descriptor. Run the service in the foreground. |
| Readiness timeout | Verify the GET path answers 200 without needing an order. Check startup time against the readiness and batch budgets. |
| Step timeout or incomplete response | Check the numbered step, response framing and body length. Reduce the batch if the enclosing budget is exhausted. |
| Redirect rejected | Use the final local path directly. All 3xx except 304 are rejected. |
| Malformed response, size limit or invalid JSON | Use HTTP/1 with complete CRLF headers and a valid body. Header block and body each have a 64 KiB limit, even for status-only checks. Entire v1 frames must fit 256 KiB. Select text for non-JSON responses. |
| Unstable or unconfirmed | Inspect random fields and external state. Select only reviewed fields. Keep later requests that need earlier ones in the same case. |
