# Replay JavaScript and TypeScript exports

> **Adapter reference.** Teams use the [GitHub Actions PR check](pull-requests.md). The commands below are for contributors reproducing or debugging a comparison.

Does an empty options object clear a query? Call the same function with no arguments, with `{}` and with `null`. The last call rejects. In these examples only the second call changes. A reviewer chooses whether to preserve that change.

Use Linux or macOS, Python 3.11+, Git with both commits available, and **Node.js 24 or 26** on PATH. Use a trusted toolchain outside the target project. Replay runs code with your permissions. Review both commits, the inputs and the adapter. Use a disposable environment without credentials and exclude private inputs and results. See [SECURITY.md](../SECURITY.md).

## Installed example

With the [installed command](installation.md) active, create the example commits below. From the project root run these commands against HEAD and its parent. The checkout commands below remain available from the Undertow source root.

```sh
cd "$repo"
undertow doctor
undertow review --output .undertow/example
```

For discovery, [install the locked compiler](installation.md#optional-native-tools) and run `undertow init` on a comparison without a configuration. The examples already include a reviewed file. After review run `undertow export --evidence .undertow/example --expect base` to verify that behavior.

## Try both projects

From the Undertow root in a fresh Python environment, install the dependencies below. npm installs the adapter's locked TypeScript 5.9.3 locally. Explicit JavaScript replay needs only the Python dependencies and Node. Discovery for either language and TypeScript execution need the compiler. Python probes need neither npm nor Node.

```sh
python3 -m pip install 'jsonschema==4.25.1' 'PyYAML==6.0.3'
node --version
npm ci --prefix src/undertow/javascript --ignore-scripts --no-audit
```

Use `example=javascript` for the [ES module](../examples/javascript-replay/javascript/) or `example=typescript` for the [two-file TypeScript project](../examples/javascript-replay/typescript/). Run these commands once per project.

```sh
example=javascript
demo=$(mktemp -d)
repo="$demo/project"
cp -R "examples/javascript-replay/$example" "$repo"
git -C "$repo" init -q --template=
git -C "$repo" add .
git -C "$repo" -c user.name=Demo -c user.email=demo@example.invalid commit -qm preserve
python3 - "$repo" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
if (root / "query.mjs").exists():
    source = root / "query.mjs"
    source.write_text(source.read_text().replace('?? "?page=2"', '?? ""'))
else:
    source = root / "options.ts"
    source.write_text(source.read_text().replace('"?page=2"', '""'))
PY
git -C "$repo" -c user.name=Demo -c user.email=demo@example.invalid commit -qam clear
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/review"
cat "$demo/review/report.json"
```

Expect three comparable cases and one confirmed difference. The base returns `"?page=2"` for empty options and head returns `""`. Both preserve the query when options are omitted and both reject with `TypeError` for null.

## Supply a scenario

```yaml
version: 1
name: query
javascript:
  module: ./query.mjs
  export: query
cases:
  omitted: []
  empty: [{}]
  rejected: [null]
```

The checkout reads one reviewed `undertow.yml` from the working tree or an explicit `--config` file before resolving the merge base and committed head. A case contains a positional **argument list**. To pass one array, wrap it in another array. Use JSON scalars, arrays and objects. Inputs must fit the JavaScript safe integer range (±9007199254740991). JavaScript uses one Number type for both `0` and `0.0`. Boolean false remains distinct.

The [schema](../schema/undertow-v1.schema.json), [YAML rules and overrides](command-replay.md#configure-one-scenario) cover version, names, 1–40 cases, timeout, repeats and finding limit. Choose one of `javascript`, [`python`](behavior-replay.md), `command` or [`http`](http-replay.md#configure-undertowyml) and use its matching checkout. Native replay rejects command preparation, environment and stream comparison fields. Explicit `--timeout-ms` (1–8000, default 2000 per invocation), `--repeats` (2–5, default 2) and `--max-findings` (1–40, default 40) override valid settings.

## Supported projects

- Use a regular source file under the snapshot root with an explicit `./` path. Select a named ESM function or a function property on CommonJS `module.exports`, for example `exports.query = function (options) { ... }`. The worker calls it without a receiver. Use `.mjs` for ESM, `.cjs` for CommonJS or `.js` with the project's package type. Use built-ins and local source imports. Classes, methods requiring a receiver and a standalone CommonJS function export are outside this interface.
- For TypeScript select a `.ts` file. Use ESM and relative imports ending in `.js` as in [query.ts](../examples/javascript-replay/typescript/query.ts). On every batch and isolated confirmation, the adapter transpiles the revision's non-declaration TypeScript sources to ES2022 modules in an empty directory. It runs only the emitted tree. This path performs syntactic checks without type checking, project scripts or tsconfig processing. A syntax error elsewhere in the source tree can prevent the build. JSX, project references, path aliases, mixed JS/TS builds, and data assets are unsupported. This contributor command does not install dependencies. The [Actions review](pull-requests.md#project-dependencies) supports locked npm packages.
- Use small self-contained projects. Symlinks, `node_modules`, `build`, `out` and `dist` directories are excluded. Discovery and compilation also skip hidden directories. JavaScript execution excludes `.js` beside same-stem `.ts`. In Actions, a fresh copy of the prepared dependencies accompanies the filtered tree. The worker checks resolved file paths for ordinary Node imports and requires them inside the case tree. Missing or outside modules invalidate the call, including caught resolution failures. Unknown generated files elsewhere may look like ordinary JavaScript. Review source paths and use [command replay](command-replay.md) for a project-specific build.

## Discover and edit

From either example above, ask for suggestions without importing project code.

```sh
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --discover --output "$demo/suggestions"
cat "$demo/suggestions/discovery.json"
cat "$demo/suggestions/"*.yml
```

Inspect `discovery.json` for the exact commits, paths to suggestions and skip reasons. For the JavaScript project, edit `01-query.yml` to replace the sample arguments with the three cases above. Run the edited file against the same commits.

```sh
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --config "$demo/suggestions/01-query.yml" \
  --output "$demo/edited"
```

Discovery compares declaration text in syntax trees for up to twelve modified source files in sorted path order. It suggests up to six named top-level ESM function declarations in source order, including async functions, with the same zero or one simple parameter on both sides. A zero-parameter function gets `[]`. A one-parameter function gets `[0]` and `[false]`. These samples have no inferred type or semantic meaning. Supply meaningful inputs yourself. CommonJS, re-exports, arrow assignments, default exports, destructuring, generators, additions, removals and changes only in dependencies need manual review. In the TypeScript example discovery sees the changed helper. The explicit scenario exercises its caller.

Discovery exits 0 when suggestions exist and 1 when none are available. It never issues a comparison. Use a fresh output directory for each command. Invalid options and scenario errors exit 2.

## Read the evidence

Argument object key order matters at every nesting level. The [input identity rule](adr/0010-ordered-input-identity.md) includes that order in the canonical hash. Reordering keys requires a new review, even if the outputs happen to match. For a review made before this rule, rerun it if any argument contains an object with two or more keys. Return value comparison still ignores object key order.

Native report v1 has `kind: javascript`. Read `summary.md` and `report.json` together. Check the commit pair, reviewed scenario, ordered cases, dispositions and [coverage](behavior-replay.md#coverage). Each confirmed finding includes the case, both revision-tagged observations and the [canonical evidence ID](behavior-replay.md#behavior-report-schema). The same status rules apply as for command replay. A finding or a comparable run without a target diagnostic exits 0. Unavailable replay exits 1. See [Keep one behavior](#keep-one-behavior) for optional export.

| Result | Interpretation |
| --- | --- |
| `returned` | Synchronous value or fulfilled promise. Supports null, booleans, strings, finite safe numbers, dense arrays and plain objects with enumerable data properties. |
| `raised` | A named Error observed as `throw:TypeError` or `reject:TypeError`, for example. Constructor name and failure mode count. Messages and stacks are excluded. |
| `unsupported` | Includes non-Error throws or rejections, undefined, BigInt, unsafe integers, negative zero, non-finite numbers, functions, symbols, cycles and custom objects. Check partial coverage. |
| `unavailable` | Includes missing or invalid targets, build failures, crashes, output overflow, invalid frames and timeouts. No application observation was established. |

Each input runs in a fresh process and copy with a temporary home and temporary file directory. The worker bounds combined stdout and stderr to 64 KiB and reads outcomes separately. The [v1 message limits](adapters.md#implement-the-process-boundary) apply. Startup, copies, building and execution share eight seconds per call within the 45-second comparison budget. A worker reserves 250 ms for cleanup and response. The program group is killed after completion, failure or timeout. Abrupt worker termination, detached children, custom loaders, direct filesystem access and external effects remain outside these protections. Temporary trees provide no sandbox.

## Keep one behavior

The adapter supports `execute`, `discover`, `generate` and `verify`. Export uses the built-in [node:test runner](adr/0007-native-test-runner.md) on Node 24 or 26. There is no extra test package. Use the same example repository and commits as above. Review the finding before choosing which behavior to keep.

```sh
id=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["findings"][0]["evidence_id"])' "$demo/review/report.json")
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/preserve" \
  --finding "$id" --expect base
cat "$demo/preserve/verification.json"
```

Each command replays the reviewed configuration against committed sources. With multiple findings, supply one full `--finding` ID. A single finding can be selected by `--expect` alone. An ID binds the scenario definition, case name and arguments, both commits and both typed observations. Editing that case or changing the selected module invalidates the old selection. Keep the same configuration and overrides when repeating a comparison.

Choose `--expect base` to preserve the original query or `--expect head` to keep the new empty string. Use a fresh output directory each time. Without `--expect`, replay saves just the report and summary. Add `--draft-only` to a choice to generate `draft.test.mjs` without running the test or writing a verification record. Drafts are unverified. Only `--runner node:test` is supported and it is the default.

Verification copies the exact generated source into two new snapshots. Each TypeScript side gets its own clean build. The coordinator saves `regression.test.mjs` only for a pass on the chosen revision and a failure at the generated assertion with the recorded opposite value. For this choice, expect base `pass`, head `fail` and head proof `actual` equal to `{"returned":""}`. Check `verified`, the commit pair, evidence ID, assertion ID and SHA-256 of the draft in the proofs. Keep the test with its record. Editing a saved file breaks that binding.

A failed selection or verification exits 1. Invalid options, configuration or an existing output directory exit 2. Inspect stderr and, when verification ran, `diagnostics` in `verification.json`. A missing dependency, skipped test, extra test, unrelated assertion, setup or teardown error, timeout, edited draft or unexpected observation cannot authorize a save. The runner gets the configured per-case timeout, including startup. Each verification side has a 30-second outer budget. Project imports of `node:test` during the call, custom runners and custom loaders are unsupported. Use a free `regression.test.mjs` filename in the execution root.

### Run the saved test independently

Run from the source root for JavaScript or the root of a clean ES2022 module build for TypeScript. The test uses only Node built-ins and the target. For the two sample projects the following commands exercise the base choice on both revisions. The TypeScript command uses the locked compiler for convenience. An independent installation of TypeScript 5.9.3 works too.

```sh
tsc="$PWD/src/undertow/javascript/node_modules/typescript/bin/tsc"
for side in base head; do
  ref=HEAD
  if [ "$side" = base ]; then ref='HEAD^'; fi
  tree="$demo/$side"
  mkdir "$tree"
  git -C "$repo" archive "$ref" | tar -x -C "$tree"
  if [ -f "$tree/query.ts" ]; then
    (cd "$tree" && node "$tsc" --noCheck --target es2022 --module es2022 \
      --outDir emit query.ts options.ts)
    tree="$tree/emit"
    echo '{"type":"module"}' > "$tree/package.json"
  fi
  cp -n "$demo/preserve/regression.test.mjs" "$tree/"
  (cd "$tree" && node --test regression.test.mjs)
done
```

The final head run deliberately exits 1. Inspect the assertion diff for the empty query. With the head choice the two results reverse. Use the same clean build layout when adopting a TypeScript test. Running against existing emitted files can exercise stale code. Run the project's ordinary checks separately before adopting the test.
