"""Run undertow try, without any input, on a frozen set of pull requests."""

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
# The reason why a test fails can name a temporary folder of this machine.
TEMPORARY = re.compile(re.escape(str(Path(tempfile.gettempdir()).resolve())) + r"/\w+")


def observe(source, case, environment):
    """Check out one head in a disposable clone and return the saved report with its duration."""
    with tempfile.TemporaryDirectory() as directory:
        project = Path(directory) / "project"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", source, project], check=True)
        subprocess.run(["git", "-C", project, "checkout", "-q", "--detach", case["head"]], check=True)
        if environment:
            (project / ".venv").symlink_to(environment)
        start = time.monotonic()
        run = subprocess.run([Path(sys.executable).with_name("undertow"), "try", "--against", case["base"]],
                             cwd=project, text=True, capture_output=True)
        seconds = round(time.monotonic() - start, 1)
        print(case["id"], f"exit={run.returncode}", f"{seconds}s", flush=True)
        paths = list((project / ".undertow").glob("try-*/report.json"))
        report = json.loads(paths[0].read_text()) if paths else {
            "status": "unavailable", "message": run.stderr.replace(directory, "<tmp>").strip()}
    return {"id": case["id"], "classification": case["classification"], "seconds": seconds, **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", required=True, type=Path, help="Directory with OWNER/NAME.git bare clones")
    parser.add_argument("--output", required=True, type=Path, help="New JSON file")
    parser.add_argument("--cases", type=Path, default=HERE / "historical.json", help="Frozen pull requests and labels")
    parser.add_argument("--environments", type=Path, help="Directory with a virtual environment per project NAME")
    parser.add_argument("--jobs", type=int, default=1, help="Pull requests of one repository to compare at once")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())["cases"]

    def repository(name):
        source = args.repos.resolve() / f"{name}.git"
        environment = args.environments and args.environments.resolve() / name.split("/")[1]
        with ThreadPoolExecutor(args.jobs) as pool:
            return list(pool.map(lambda case: observe(source, case, environment),
                                 [case for case in cases if case["repository"] == name]))

    # HTTPX tests share a fixed port, so by default each repository runs its cases one at a time.
    names = sorted({case["repository"] for case in cases})
    with ThreadPoolExecutor() as pool:
        results = [result for batch in pool.map(repository, names) for result in batch]
    with args.output.open("x", encoding="utf-8") as stream:
        text = json.dumps({"python": sys.version.split()[0], "platform": sys.platform, "cases": results}, indent=1)
        stream.write(TEMPORARY.sub("<tmp>", LOGIN.sub(r"\1<redacted>", text)) + "\n")


if __name__ == "__main__":
    main()
