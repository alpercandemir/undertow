"""Synthetic comparison corpus for automatic discovery. Always write to a new location."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Language, target, original declaration, edit and a hand-picked caller.
# The final tuple for each language preserves the observed behavior.
EXAMPLES = [
    ("py", "cool", "def cool(c: float): return c < -2.5", "<", "<=", [-2.5]),
    ("py", "role", "def role(s: str): return s == 'guest'", "guest", "staff", ["staff"]),
    ("py", "first", "def first(xs: list[int]): return xs[0] if xs else None", "None", "0", [[]]),
    ("py", "retry", "LIMIT = 17\ndef retry(n: int): return n < LIMIT", "<", "<=", [17]),
    ("py", "area", "def area(x, y): return x * y", "*", "+", [3, 4]),
    ("py", "visible", "def visible(v: bool): return v", "return v", "return bool(v)", [False]),
    ("mjs", "route", "export function route(o = {}) {return o.page ?? 1}", "??", "||", [{"page": 0}]),
    ("mjs", "trim", "export function trim(s) {return s === 'off' ? 0 : 1}", "0 :", "false :", ["off"]),
    ("mjs", "quota", "export async function quota(n) {return 65 >= n}", ">=", ">", [65]),
    ("mjs", "ready", "export const ready = () => true", "true", "false", []),
    ("mjs", "api", "export function api() {return 'v2'}", "v2", "v3", []),
    ("mjs", "sign", "export function sign(n) {return n < 0}", "n < 0", "0 > n", [-3]),
    ("ts", "archive", "export function archive(v: boolean) {return v}", "return v", "return !v", [True]),
    ("ts", "title", "export function title(s: string) {return s || '?'}", "||", "??", [""]),
    ("ts", "cap", "export function cap(n: number) {return n <= 12}", "<=", "<", [12]),
    ("ts", "choice", "export function choice(x?: {tag?: string}) {return x?.tag ?? 'A'}", "'A'", "'B'", [{}]),
    ("ts", "delta", "export function delta(a: number, b: number) {return a-b}", "a-b", "b-a", [1, 5]),
    ("ts", "empty", "export function empty() {return ''}", "''", "String()", []),
]


def measure(row):
    ext, name, source, old, new, args = row
    directory = OUTPUT / name
    repo = directory / "project"
    repo.mkdir(parents=True)
    env = {"PATH": os.environ["PATH"], "HOME": str(directory), "LC_ALL": "C.UTF-8",
           "PYTHONPATH": str(ROOT / "src"), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"}

    def git(*argv):
        return subprocess.check_output(["git", *argv], env=env, cwd=repo, text=True).strip()

    def commit(files, label):
        for path, text in files.items():
            (repo / path).write_text(text + "\n")
        git("add", ".")
        git("commit", "-qm", label)
        return git("rev-parse", "HEAD")

    def run(label):
        out = directory / label
        out.mkdir()
        subprocess.run([sys.executable, "-PB", "-m", "undertow.actions", "review"], cwd=repo,
                       env=dict(env, RUNNER_TEMP=str(out), GITHUB_OUTPUT=str(out / "outputs"),
                                HEAD_SHA=head, GITHUB_STEP_SUMMARY=str(out / "summary")),
                       timeout=75, check=True)
        record = json.loads((out / "undertow-review/plan.json").read_bytes())
        totals = record["coverage"]
        return {"plan_sha256": record["plan_sha256"], "targets": record["plan"]["targets"],
                "eligible": record["plan"]["eligible"], "coverage": totals,
                "findings": totals["counts"].get("confirmed_difference", 0), "seconds": record["seconds"],
                "configured_findings": (len(record["results"][0]["findings"]) if label == "supplement" else 0)}

    git("init", "-q", "--template=", "--initial-branch=main", "--object-format=sha1")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    filename = "api." + ext
    base = commit({filename: source}, "base")
    head = commit({filename: source.replace(old, new)}, "head")
    git("switch", "-q", "--detach", base)
    automatic = run("automatic")
    config = {"version": 1, "name": name}
    files = {}
    if ext == "py":
        config["python"] = {"probe": "./probe.py", "modules": ["api"]}
        value = args[0] if len(args) == 1 else args
        call = "x" if len(args) == 1 else "*x"
        files["probe.py"] = (f"from api import {name}\nCASES = {{'example': {value!r}}}\n"
                             f"def probe(x): return {name}({call})")
    else:
        config.update(javascript={"module": "./" + filename, "export": name}, cases={"example": args})
    target = commit({**files, "undertow.yml": json.dumps(config)}, "reviewed input")
    supplement = run("supplement")
    print(name, automatic["eligible"], automatic["findings"], supplement["configured_findings"], flush=True)
    return dict(name=name, language=ext, base=base, head=head, target=target,
                automatic=automatic, supplement=supplement)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    options = parser.parse_args()
    OUTPUT = options.output.resolve()
    OUTPUT.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=options.jobs) as pool:
        results = list(pool.map(measure, EXAMPLES))
    (OUTPUT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
