"""Run undertow try, without any input, on the frozen historical pull requests."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
# HTTPX tests use made-up logins. Leave them out of the published record.
LOGIN = re.compile(r"(Basic |auth-token': ')[\w+/=]+")


def observe(source, case):
    """Check out one head in a disposable clone and return the saved report with its duration."""
    with tempfile.TemporaryDirectory() as directory:
        project = Path(directory) / "project"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", source, project], check=True)
        subprocess.run(["git", "-C", project, "checkout", "-q", "--detach", case["head"]], check=True)
        start = time.monotonic()
        run = subprocess.run([Path(sys.executable).with_name("undertow"), "try", "--against", case["base"]],
                             cwd=project, text=True, capture_output=True)
        seconds = round(time.monotonic() - start, 1)
        print(case["id"], f"exit={run.returncode}", f"{seconds}s", flush=True)
        path, = (project / ".undertow").glob("try-*/report.json")
        report = json.loads(path.read_text())
    return {"id": case["id"], "classification": case["classification"], "seconds": seconds, **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", required=True, type=Path, help="Directory with OWNER/NAME.git bare clones")
    parser.add_argument("--output", required=True, type=Path, help="New JSON file")
    args = parser.parse_args()
    cases = json.loads((HERE / "historical.json").read_text())["cases"]

    def repository(name):
        return [observe(args.repos.resolve() / f"{name}.git", case) for case in cases if case["repository"] == name]

    # HTTPX tests share a fixed port, so each repository runs its cases one at a time.
    names = sorted({case["repository"] for case in cases})
    with ThreadPoolExecutor() as pool:
        results = [result for batch in pool.map(repository, names) for result in batch]
    with args.output.open("x", encoding="utf-8") as stream:
        text = json.dumps({"python": sys.version.split()[0], "platform": sys.platform, "cases": results}, indent=1)
        stream.write(LOGIN.sub(r"\1<redacted>", text) + "\n")


if __name__ == "__main__":
    main()
