# Replay a local HTTP service

An order still returns 201 Created, but its discount changed from `0` to `null`. Does the client treat those the same? Undertow starts the service from each commit, sends the same requests and compares the responses you select. It produces a report, not a test.

You need a trusted service that can accept a listening socket. The [example](../examples/http-replay/) uses only the Python standard library. Undertow runs both commits with your permissions, so read the [security guidance](../SECURITY.md) and use synthetic data.

## Try the example

Run this from the Undertow root with the [Python environment](../AGENTS.md#checks-from-the-repository-root) active.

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

Expect one `confirmed_difference`. Both sides return 201, with `{"discount":0}` on base and `{"discount":null}` on head. The configuration ignores the generated request ID, which would otherwise make the case unstable.

To check what was stored, add a second step to the same case and run again.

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

Expect one finding with two responses on each side. Both runs give the same evidence ID.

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

The [common YAML rules](command-replay.md#configure-one-scenario) apply.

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

Every step compares the status, including 404 and 500. Add a `response` to a step to compare more.

- **`headers: [Content-Type]`** selects up to 16 names, ignoring case. A missing header gives an empty list. Names that contain cookie, auth, token, key or secret are rejected.
- **`body: text`** compares exact UTF-8. **`body: json`** compares a JSON value, where object order does not matter but array order, missing fields and types do.
- **`fields: [discount]`** keeps only the named top-level properties. **`ignore_json: [request_id]`** drops exactly those scalar properties. Use one or the other, with 1–8 names. A rule that would drop an object, an array or every field makes the case unavailable.

## Service lifetime and evidence

Undertow listens on a free port of 127.0.0.1 and passes the open socket to the service in `UNDERTOW_FD`, as in [orders.py](../examples/http-replay/orders.py). Keep the service in the foreground. Store changing data in the empty directory `UNDERTOW_STATE`. Every case gets a new process, project copy, home and state directory. Steps within a case share the service.

All steps must complete, or the partial responses are discarded. The client connects only to that socket and rejects redirects. The usual [time limits](behavior-replay.md#time-limits-and-isolation) apply, including preparation. Detached processes and external requests made by the project are not contained.

**Selected responses are public**, including any echoed data. Logs, arguments, paths and request payloads stay out of the report and appear only as hashes, which can reveal guessable inputs. [Statuses, coverage](behavior-replay.md#read-the-result) and [evidence IDs](behavior-replay.md#behavior-report-schema) work as they do for Python, with [request key order](architecture.md#evidence-and-identity) included in the ID.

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
