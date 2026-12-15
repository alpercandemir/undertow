"""Synthetic Actions reliability matrix. No GitHub access, only disposable Git histories."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_writer import Writer
from undertow.publication import preview

MATRIX = ("small", "multi", "mixed", "unsupported", "over-budget")


def inputs(case):
    """Use these same files on hosted branches. Keep mixed settings on the target."""
    source = "def fee(x: int): return 0 if x >= 100 else 5\n"
    count = {"multi": 4, "over-budget": 14}.get(case, 1)
    if case == "unsupported":
        source = source.replace("x: int", "x: int, y: int")
    files = {f"m{i:02}.py": source for i in range(count)}
    if case == "over-budget":
        files["m01.py"] = "def fee(x: int):\n    import time\n    time.sleep(30)\n    return x >= 100\n"
    changed = {k: v.replace(">=", ">") for k, v in files.items()}
    call = "fee(99, 0)" if case == "unsupported" else "fee(99)"
    files["tests/test_control.py"] = f"from m00 import fee\n\ndef test_low(): assert {call} == 5\n"
    if case == "mixed":
        files.update({"undertow.yml": "version: 1\nname: fee\npython: {probe: ./probe.py, modules: [m00]}\n"
                      "max_findings: 4\n",
                      "probe.py": "from m00 import fee\nCASES = {'threshold': 100, 'control': 50}\n"
                      "def probe(x): return fee(x)\n"})
    return files, changed


def optional(fixture, body, row, output):
    key, = re.findall(r"`(ut1\.[a-f0-9.]+)`", body)
    start = time.monotonic()
    fixture.proof = fixture.verify(key, "head")
    row["verification"] = round(time.monotonic() - start, 4)
    fixture.manual_env, fixture.fetch = fixture.inputs(key, "head")
    fixture.ref = "refs/heads/fee"
    fixture.git("update-ref", fixture.ref, fixture.head)
    fixture.protected = False
    fixture.mutations.clear()
    fixture.new_commits = []
    fixture.interrupt = "lost"
    fixture.upload()
    start = time.monotonic()
    summary = fixture.write()
    row["write"] = round(time.monotonic() - start, 4)
    fixture.write(1)
    fixture.assertEqual(len(fixture.mutations), 1)
    commit, = fixture.new_commits
    row["test_commit"] = commit
    fixture.assertEqual(fixture.git("rev-parse", commit + "^"), fixture.head)
    fixture.assertEqual(fixture.git("diff", "--name-status", fixture.head, commit), "A\t" + fixture.proof["path"])
    (output / "proposal.zip").write_bytes(fixture.bundle)
    (output / "writer.md").write_text(summary)


def measure(args, row):
    case = row["case"]
    out = args.output / f'{row["condition"]}-{row["pass"]}-{case}'
    out.mkdir()
    fixture = Writer()
    try:
        fixture.engine, fixture.revision = args.engine, args.revision
        fixture.setUp()
        fixture.env["UNDERTOW_ENGINE"] = args.engine
        files, head = inputs(case)
        files[".github/workflows/undertow.yml"] = args.caller.read_text()
        fixture.history(files, head)
        row.update(base=fixture.base, head=fixture.head, target=fixture.target)
        env = dict(PATH=os.environ["PATH"], HOME=str(out), RUNNER_TEMP=str(out), HEAD_SHA=fixture.head,
                   GITHUB_OUTPUT=str(out / "outputs"), GITHUB_STEP_SUMMARY=str(out / "summary"),
                   UNDERTOW_ENGINE=args.engine)
        start = time.monotonic()
        wall = datetime.now(timezone.utc)
        row["started"] = wall.isoformat()
        env["UNDERTOW_STARTED"] = str(int(time.time()))
        python = fixture.directory / "tool/bin/python"
        with (out / "install.log").open("wb") as log:
            for command in ([sys.executable, "-Im", "venv", python.parents[1]],
                            [python, "-Im", "pip", "install", "--no-cache-dir", "--no-index",
                             "--find-links", args.wheels, "undertow[pytest]==0.10.0"]):
                subprocess.run(command, env=env, check=True, timeout=120, stdout=log, stderr=log)
        row["install"] = round(time.monotonic() - start, 4)
        run = subprocess.run([python, "-IBm", "undertow.actions", "review"], env=env, cwd=fixture.worktree,
                             timeout=540, capture_output=True)
        ready = time.monotonic()
        fixture.review = out / "undertow-review"
        row["exit"] = run.returncode
        if (out / "summary").is_file():
            row["summary_upper"] = round(ready - start, 4)
        index = json.loads((fixture.review / "plan.json").read_bytes())
        row.update(index["seconds"])
        if row["first_comparable"] is not None:
            row["first_from_start"] = round(index["review_started_epoch"] - wall.timestamp()
                                            + row["first_comparable"], 4)
        row.update(status=index["status"], coverage=index["coverage"], partial=index["partial"],
                   plan=index["plan_sha256"], receipts=index["receipt_sha256"])
        fixture.assertFalse(list(out.rglob("verification.json")))
        if case == "unsupported":
            # An empty plan clears proven feedback. Validate its actual archive too.
            import io
            import zipfile
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for path in fixture.review.iterdir():
                    archive.write(path, path.name)
            fixture.data = data.getvalue()
            body = preview(fixture.data, "review", fixture.target, fixture.base, fixture.head, fixture.engine)
            fixture.assertEqual(body, "")
        else:
            body = fixture.publish()
        row["total"] = round(time.monotonic() - start, 4)
        row["archive"] = hashlib.sha256(fixture.data).hexdigest()
        (out / "archive.zip").write_bytes(fixture.data)
        (out / "comment.md").write_text(body)
        fixture.assertEqual(run.returncode, 0)
        expected = dict(zip(MATRIX, [3, 12, 4, 0, 15]))[case]
        fixture.assertEqual(row["coverage"]["comparable"], expected)
        if case == "over-budget":
            fixture.assertEqual(row["coverage"]["counts"]["unavailable"], 3)
            fixture.assertNotIn("ut1.", body)
        if case == "small" and row["condition"] == "cold" and row["pass"] == 1:
            optional(fixture, body, row, out)
    except Exception as error:
        row["failure"] = type(error).__name__
        import traceback
        (out / "failure.log").write_text(traceback.format_exc())
    finally:
        fixture.doCleanups()
        (out / "sample.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("wheels", "caller", "output"):
        parser.add_argument("--" + key, type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    args.output.mkdir()
    rows = []
    for condition, workers in (("cold", 1), ("loaded", 5)):
        for repeat in (1, 2):
            with ThreadPoolExecutor(workers) as pool:
                tasks = [pool.submit(measure, args, {"condition": condition, "pass": repeat, "case": case})
                         for case in MATRIX]
                rows.extend(t.result() for t in tasks)
    result = dict(engine=args.engine, revision=args.revision, caller=hashlib.sha256(args.caller.read_bytes()).hexdigest(),
                  platform=platform.platform(), python=platform.python_version(), samples=rows)
    (args.output / "matrix.json").write_text(json.dumps(result, indent=2) + "\n")
    return int(any("failure" in row for row in rows))


if __name__ == "__main__":
    sys.exit(main())
