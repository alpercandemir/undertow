# Replay JavaScript and TypeScript exports

Does an empty options object clear a query? Call the same function with no arguments, with `{}` and with `null`, on two commits. In these examples only the second call changes.

You need **Node.js 24 or 26** on PATH, outside the project under review. Undertow runs both commits with your permissions, so read the [security guidance](../SECURITY.md). In your own project, use the [installed command](installation.md#review-your-branch) with the [locked compiler](installation.md#optional-native-tools).

## Try both projects

Run this from the Undertow root in a fresh Python environment. TypeScript and discovery need the compiler that npm installs here.

```sh
python3 -m pip install 'jsonschema==4.25.1' 'PyYAML==6.0.3'
node --version
npm ci --prefix src/undertow/javascript --ignore-scripts --no-audit
```

Set `example` to [`javascript`](../examples/javascript-replay/javascript/) or [`typescript`](../examples/javascript-replay/typescript/).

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

Expect three comparable cases and one difference. For empty options, base returns `"?page=2"` and head returns `""`.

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

Each case is a list of positional **arguments**. `[]` omits the argument and `[{}]` passes an empty object. Inputs must be JSON values within the safe integer range. JavaScript has one Number type, so `0` and `0.0` are equal, but `false` is distinct. The [common YAML rules and settings](command-replay.md#configure-one-scenario) apply, without `prepare`, `env` and `compare`.

## Supported projects

- **Source file.** A regular file with an explicit `./` path. Use `.mjs` for ES modules, `.cjs` for CommonJS, or `.js` with the project's package type. Imports may be built-ins and local files.
- **Export.** A named ES module function, or a function property of `module.exports`. Classes, methods that need a receiver and a function exported as `module.exports` itself are unsupported.
- **TypeScript.** ES modules with relative imports ending in `.js`, as in [query.ts](../examples/javascript-replay/typescript/query.ts). Each run transpiles the committed sources to ES2022 in an empty directory. There is no type check, and `tsconfig.json` and project scripts are ignored. A syntax error anywhere can fail the build. JSX, project references, path aliases, mixed JS and TS builds and data files are unsupported.
- **Left out of the copy.** Symlinks, `node_modules`, `build`, `out`, `dist`, and `.js` files beside a `.ts` file of the same name. Imports must resolve inside the copy. The [Actions review](scenario-review.md#project-dependencies) adds locked npm packages. For a project with its own build, use [command replay](command-replay.md).

## Discover and edit

Discovery suggests scenarios without running project code.

```sh
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --discover --output "$demo/suggestions"
cat "$demo/suggestions/discovery.json"
cat "$demo/suggestions/"*.yml
```

Replace the sample arguments in a suggested file, then pass it with `--config` to the same command without `--discover`.

Discovery reads up to twelve changed files and suggests up to six named top-level ES module functions with the same zero or one simple parameter on both sides. The samples `[0]` and `[false]` have no meaning for your function. Arrow functions, default exports, re-exports, CommonJS, destructuring and generators need a scenario written by hand. `discovery.json` lists the reasons for skipping. Exit 1 means there were no suggestions.

## Read the evidence

`report.json` has `kind: javascript` and its own version. [Statuses and coverage](behavior-replay.md#read-the-result) work as they do for Python.

| Result | Interpretation |
| --- | --- |
| `returned` | Synchronous value or fulfilled promise. Supports null, booleans, strings, finite safe numbers, dense arrays and plain objects with enumerable data properties. |
| `raised` | A named Error observed as `throw:TypeError` or `reject:TypeError`, for example. Constructor name and failure mode count. Messages and stacks are excluded. |
| `unsupported` | Includes non-Error throws or rejections, undefined, BigInt, unsafe integers, negative zero, non-finite numbers, functions, symbols, cycles and custom objects. Check partial coverage. |
| `unavailable` | Includes missing or invalid targets, build failures, crashes, output overflow, invalid frames and timeouts. No application observation was established. |

Each input runs in a fresh process and copy, with 64 KiB for both output streams and the usual [time limits](behavior-replay.md#time-limits-and-isolation). The order of object keys in arguments is part of the [input's identity](architecture.md#evidence-and-identity) at every level, so reordering them requires a new review. It does not matter in results.

## Keep one behavior

Choose `--expect base` or `--expect head` to save a test for the built-in `node:test` runner.

```sh
id=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["findings"][0]["evidence_id"])' "$demo/review/report.json")
python3 -IB actions/behavior-replay/javascript.py \
  --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/preserve" \
  --finding "$id" --expect base
cat "$demo/preserve/verification.json"
```

Undertow writes `regression.test.mjs` only if the test passes on the chosen commit and fails at its assertion with the recorded value on the other. Expect base `pass`, head `fail` and `{"returned":""}` as the actual value on head. `verification.json` records both commits, the evidence ID and the hash of the test. If verification fails, read its `diagnostics`.

With several findings, pass one full `--finding` ID. It covers the scenario, arguments, both commits and both results, so changing any of them invalidates it. `--draft-only` saves an unverified `draft.test.mjs`.

### Run the saved test independently

The test uses only Node built-ins and your module. Run it from the source root for JavaScript, or from a clean ES2022 build for TypeScript. Old build output can hide a change. For the sample projects, these commands run it on both commits.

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

The final run exits 1 on purpose, because the head commit clears the query.
