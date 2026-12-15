# Replay a command from two commits

> **Adapter reference.** Teams use the [GitHub Actions PR check](pull-requests.md). The commands below are for contributors reproducing or debugging a comparison.

A store changes free shipping from `total >= 50` to `total > 50`. Does the change affect exactly 50? Check 49 and 51 as controls. Both controls should match, with one confirmed change from `free` to `paid` at 50. A reviewer decides which rule to keep.

Use Linux or macOS, Git with both revisions available, Python 3.11+ and the trusted project toolchain. Keep the checkout scripts, package, protocol and configuration schema together. Review the configuration, tools and **both commits** before executing them. Temporary directories provide no sandbox. Use public inputs and outputs in a disposable environment without credentials. See [security guidance](../SECURITY.md).

## Installed example

With the [installed command](installation.md) active, create the example commits below. From the project root run these commands against HEAD and its parent. The checkout commands below remain available from the Undertow source root.

```sh
cd "$repo"
undertow doctor
undertow review --output .undertow/example
```

This adapter supplies replay evidence only.

## Try the example

Run from the Undertow root in a fresh Python environment. Choose `python`, `node` or `c`. The [Node fixture](../examples/command-replay/node/) needs `node` on PATH. The [C fixture](../examples/command-replay/c/) needs `cc` and standard C headers. The [Python fixture](../examples/command-replay/python/) needs only `python3`.

```sh
python3 -m pip install 'jsonschema==4.25.1' 'PyYAML==6.0.3'
example=python
demo=$(mktemp -d)
repo="$demo/project"
cp -R "examples/command-replay/$example" "$repo"
git -C "$repo" init -q --template=
git -C "$repo" add .
git -C "$repo" -c user.name=Demo -c user.email=demo@example.invalid commit -qm inclusive
python3 - "$repo" <<'PY'
from pathlib import Path
import sys
source, = Path(sys.argv[1]).glob("shipping.*")
source.write_text(source.read_text().replace(">= 50", "> 50"))
PY
git -C "$repo" -c user.name=Demo -c user.email=demo@example.invalid commit -qam exclusive
python3 -IB actions/behavior-replay/command.py \
  --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/review"
cat "$demo/review/report.json"
```

For your project, set `--repo` to its root and `--against` to the target branch. Head defaults to committed HEAD. The comparison uses the single merge base and the candidate commit. Supply a new output directory. Explicit paths resolve from the caller's working directory. By default Undertow reads `undertow.yml` from the target working tree once. Use `--config path/to/reviewed.yml` to select a different trusted file, including for a bare repository. Neither archive supplies the scenario.

For native function calls use the [JavaScript and TypeScript checkout](javascript-replay.md). For a foreground service use the [HTTP configuration](http-replay.md#configure-undertowyml). All three entry points read the same schema and each accepts its own scenario kind.

## Configure one scenario

```yaml
version: 1
name: shipping
command: [python3, ./shipping.py, "{input}"]
cases:
  below: 49
  threshold: 50
  above: 51
```

Associate `undertow.yml` with the [Draft 2020-12 schema](../schema/undertow-v1.schema.json) in your YAML editor. For the YAML language server, copy the schema next to the file and put `# yaml-language-server: $schema=./undertow-v1.schema.json` on the first line. The checkout always validates against its own published schema before launching Git or the adapter.

| Setting | Meaning |
| --- | --- |
| `version`, `name` | Version 1. Name the scenario and each case with 1–80 ASCII letters, digits, underscores, dots or hyphens. Start with a letter, digit or underscore. |
| `cases` | Map 1–40 unique names to JSON values in review order. Quote numeric names. Use explicit `null` for an empty value. |
| `command` | Nonempty argument array. Use a local executable like `./shipping` or a PATH tool with a local file like `[node, ./shipping.js, "{input}"]`. Include at least one explicit project path. |
| `prepare` | Optional ordered list of up to eight argument arrays. The compiled example uses `[[cc, -std=c11, shipping.c, -o, shipping]]`. No input placeholders. |
| `env` | Optional mapping of portable variable names to literal strings. Quote numeric and boolean strings. Reserved names are PATH, LC_ALL, HOME and TMPDIR. |
| `timeout_ms` | 1–8000 milliseconds per program or preparation step, default 2000. The enclosing deadline can shorten this. |
| `repeats` | 2–5 full batch runs per revision, default 2. A difference also needs a fresh single-case run on each side. |
| `max_findings` | 1–40 confirmed findings, default 40 so later controls are normally counted. |
| `compare` | Optional output rules below. Status always counts. |

A valid file takes precedence over defaults. Explicit `--timeout-ms`, `--repeats` and `--max-findings` override valid file values. Repeated flags, unknown fields and invalid settings fail before launch. Use one UTF-8 YAML document up to 256 KiB. The reader recognizes plain JSON numbers, lowercase booleans and null. Other plain scalars such as `yes` and dates stay strings. Quote strings containing YAML punctuation. Duplicate or non-string keys, merges, aliases, explicit tags and implicit empty values fail. The reader also checks [v1 message limits](adapters.md#implement-the-process-boundary) and rejects decimal values that lose precision when serialized again.

### Arguments and execution

Quote the whole placeholder. `"{input}"` passes a string unchanged and other values as compact JSON. `"{json}"` JSON-encodes even strings. Object keys sort and array order remains intact. Each substitution produces exactly one argument. Spaces, dollar signs and shell punctuation in the input stay literal. There is no shell expansion, variable interpolation or second substitution. Omit placeholders for a fixed invocation. Braces in configured arguments are reserved. NUL cannot be passed in a literal argument. The called tool can still interpret options or code. Review its arguments accordingly.

Commands start in a temporary project root. Spell local executables and project files with `./` and simple path components like `./dist/price`. Use bare names for installed tools. Absolute paths and parent traversal in configured argument arrays are rejected. Local paths must resolve inside the snapshot. Each explicit `./` command path must be a regular file when run. Preparation can name files it will create. Tools resolve through absolute PATH directories from the adapter environment, with the system default as fallback. Use a trusted toolchain outside the project. Undertow checks the declared paths. Transitive dependencies and interpreter loading remain the reviewer’s responsibility.

For every batch and confirmation, the coordinator copies the pristine Git archive. Preparation runs in that copy. Write build products there and ensure the build refreshes any committed artifacts. Each case gets its own copy of the prepared files. The checkout and other revision never supply missing products. Preparation steps share a temporary home and temporary file directory. Each case gets fresh ones. Programs receive PATH, LC_ALL=C.UTF-8, HOME, TMPDIR and declared variables, with closed input. No other parent environment is forwarded by the adapter.

Each call has at most eight seconds including the copy, within 45 seconds for replay. The worker reserves 250 ms for cleanup and response. It drains both streams with a combined 64 KiB limit per process, including ignored streams and preparation output. On completion, failure, timeout or overflow it kills remaining processes in the program group and waits for the direct child. Normal cleanup removes temporary files. Detached children, external caches, network effects and abrupt worker termination can escape cleanup.

### Comparison rules

By default, compare exit status and both UTF-8 streams exactly, including spaces, line endings and trailing newlines. A normal nonzero exit is an observation even with identical stdout. To compare only status, set both streams to `ignore`. To compare structured stdout, use the following settings.

```yaml
compare:
  stdout: json
  stderr: ignore
  ignore_json: [timestamp]
```

Stdout supports `text`, `ignore` and `json`. Stderr supports `text` and `ignore`. JSON mode expects one JSON value. Whitespace and object order disappear. Array order and types remain significant, including `false`, `0`, `0.0` and `null`. A nonempty `ignore_json` list requires a JSON object and removes only the exact top-level keys named. A nested timestamp still counts. Ignored fields are absent from observations.

Missing files or tools, failed preparation, signal termination, output overflow, timeout, invalid selected text and invalid JSON produce unavailable evidence. A failed preparation invalidates the batch. An oversized v1 response also invalidates the batch. Truncated output never compares. Review the case reasons and ensure your command distinguishes application exits from setup failures inside the program.

## Read the evidence

Read `summary.md` or the identical terminal output alongside `report.json`. Command report version 1 uses `kind: command` independently of Python behavior reports. It records the exact revisions, settings, ordered cases, coverage, notes and findings. Follow `evidence_id` from a case to both revision-tagged exit observations. Each includes status and the selected streams or JSON. A finding hashes its saved fields excluding the ID using the [existing algorithm](behavior-replay.md#behavior-report-schema). The scenario identifies the reviewed execution definition by SHA-256 using the same canonical JSON encoding. Keep the reviewed file for reproduction. Arguments and environment settings are omitted from the report, but inputs and observed output can reveal their contents.

The [coverage and status rules](behavior-replay.md#coverage) still apply. A confirmed difference or a clean comparable run exits 0. Unavailable replay exits 1. Invalid options or settings exit 2. Command replay supports execution only. No native test, draft or verification record is produced.
