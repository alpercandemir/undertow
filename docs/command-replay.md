# Replay a command from two commits

A store changes free shipping from `total >= 50` to `total > 50`. Does anything change at exactly 50? Undertow runs the same command on both commits and compares its exit status and output. Use this for any toolchain. It produces a report, not a test.

Review the configuration and **both commits** first, because Undertow runs them with your permissions. See the [security guidance](../SECURITY.md).

## Try the example

Run this from the Undertow root in a fresh Python environment. Set `example` to [`python`](../examples/command-replay/python/), [`node`](../examples/command-replay/node/) or [`c`](../examples/command-replay/c/). The last two need `node` or `cc` on PATH.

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

Expect one change at 50, from `free` to `paid`, and no change at 49 and 51. In your own project, use the [installed command](installation.md#review-your-branch) instead of the checkout script.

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

These rules apply to every `undertow.yml`, which must match the [schema](../schema/undertow-v1.schema.json). Undertow rejects unknown fields and invalid settings before it runs anything.

- Use one UTF-8 YAML document of at most 256 KiB.
- Only plain JSON numbers, lowercase booleans and `null` have a type. Other plain values, such as `yes` and dates, stay strings.
- Duplicate keys, merges, aliases, explicit tags and empty values are errors. So are decimals that lose precision, and values beyond the [message limits](adapters.md#implement-the-process-boundary).

### Arguments and execution

Quote the whole placeholder. `"{input}"` passes a string unchanged and any other value as compact JSON with sorted keys. `"{json}"` encodes strings too. Each placeholder becomes exactly one argument, and no shell is involved. Other braces are reserved.

Commands start in a temporary project root. Write project files as `./dist/price` and installed tools as bare names. Absolute paths and `..` are rejected, and local paths must stay inside the copy. Undertow checks only the paths you declare, not what a tool loads by itself.

Every batch and confirmation starts from a clean copy of the committed files. Preparation runs there, and each case gets its own copy of the result, with a fresh home and temporary directory. A build must refresh any committed output. Programs receive PATH, LC_ALL=C.UTF-8, HOME, TMPDIR and the variables you declare, and their input is closed.

The usual [time limits](behavior-replay.md#time-limits-and-isolation) apply. Both streams share a limit of 64 KiB per process, including preparation output. Undertow then stops the remaining processes in the program's group. Detached processes and network effects can outlive the run.

### Comparison rules

By default Undertow compares the exit status and both streams exactly, including spaces and line endings. A nonzero exit is a result, not a failure. To compare structured output, use these settings.

```yaml
compare:
  stdout: json
  stderr: ignore
  ignore_json: [timestamp]
```

`stdout` accepts `text`, `json` or `ignore`. `stderr` accepts `text` or `ignore`. JSON mode ignores whitespace and object order, and keeps array order and types. `ignore_json` removes only the named top-level keys.

A missing file or tool, failed preparation, a signal, a timeout, too much output or invalid JSON makes the case unavailable. Cut output is never compared.

## Read the evidence

`report.json` has `kind: command` and its own version. It holds the exact revisions, ordered cases, [coverage](behavior-replay.md#coverage) and findings, with the status and the streams you selected. The definition appears only as a hash, so keep the reviewed file. Inputs and output can still reveal their contents. [Statuses](behavior-replay.md#read-the-result) and [evidence IDs](behavior-replay.md#behavior-report-schema) work as they do for Python.
