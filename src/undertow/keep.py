"""Save the old or the new result of an observed difference as a test, after checking it on both commits."""

from itertools import count
import json
from pathlib import Path
import subprocess
import tempfile

from .git import environment, git_snapshot, path_in_snapshot, revisions, snapshots, uncommitted
from .onboarding import UsageError
from .python.draft import draft, Unwritable
from .python.version_file import share
from .trial import interpreter, label, parsed, record, shorten, Unavailable

KEYS = {"old": "before", "new": "after"}
OPPOSITE = {"old": "new", "new": "old"}


def last_report(repo):
    reports = (repo / ".undertow").glob("try-*/report.json")
    path = max(reports, key=lambda path: path.stat().st_mtime_ns, default=None)
    if path is None:
        raise ValueError("There is no finding to keep yet. Run undertow try first.")
    return json.loads(path.read_text(encoding="utf-8"))


def choose(report, number):
    found = {item["number"]: item for item in report["differences"] if "number" in item}
    if not found:
        raise ValueError("The last run has no finding to keep. Run undertow try again after a change.")
    if number is None and len(found) == 1:
        number, = found
    if number not in found:
        problem = "Say which finding to keep" if number is None else f"There is no finding {number}"
        raise UsageError(f"{problem}. The last run numbered them 1 to {len(found)}, as in undertow keep old 1.")
    return found[number]


def called(finding):
    arguments = finding["arguments"]
    return label(finding["function"]) + ("" if arguments is None else f"({shorten(arguments)})")


def outcome(text):
    return shorten(text) if text.startswith("raises ") else f"gives {shorten(text)}"


def names(finding, taken):
    """Yield (test name, path) next to the test that made the call, in that test's naming style."""
    origin = Path(finding["test"].split("::")[0])
    if origin.is_absolute() or ".." in origin.parts:
        raise Unwritable("the test that made it is outside the project")
    function = finding["function"].split("::")[1].strip("_").lower()
    for index in count(1):
        case = f"{function}_kept" + f"_{index}" * (index > 1)
        ends = origin.stem.endswith("_test") and not origin.stem.startswith("test_")
        path = origin.parent / (f"{case}_test.py" if ends else f"test_{case}.py")
        # pytest can reject two test files with the same name, even in different folders.
        yield f"test_{case}", path, path.name in taken


def project_files(repo):
    listed = subprocess.run(["git", "-C", repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            env=environment(), capture_output=True, check=True, timeout=60).stdout
    return {Path(name).name for name in listed.decode(errors="surrogateescape").split("\0")}


def attempt(python, tree, side, path, test, source, finding):
    """Run the test on one tree through ordinary discovery of its folder. Return what the project's code did."""
    target = path_in_snapshot(tree, path)
    if target.exists():
        raise ValueError(f"{path} already exists on the {side} commit. Nothing was saved.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    run = record(python, tree, f"the {side} commit", [str(path.parent), "-k", test])
    # A pytest setting can change the folder that test names start from.
    ran = [name for name in run["tests"] if Path(name.split("::")[0]).name == path.name]
    own = ran[0] if len(ran) == 1 and ran[0].endswith(f"::{test}") else None
    observed, name = run["calls"].get(own, {}), finding["function"]
    calls = observed.get(name) or observed.get(f"{finding.get('moved_to')}::{name.split('::')[1]}", [])
    seen = calls[0][1] if len(calls) == 1 and calls[0][0] == finding["arguments"] else None
    problems = [reason for name, reason in run["problems"].items() if Path(name.split("::")[0]).name == path.name]
    return {"collected": bool(own), "passed": run["tests"].get(own) == "passed", "outcome": seen,
            "failed": run["failures"].get(own) == ["call"], "problem": problems[0] if problems else None}


def verify(old, new, side, finding):
    """Require a pass on the chosen commit and a failure with the recorded result on the other."""
    results = {"old": old, "new": new}
    chosen, other = results[side], results[OPPOSITE[side]]
    if not chosen["collected"] and chosen["problem"] is None:
        raise ValueError("pytest does not collect the test under this project's settings. Nothing was saved.")
    if not chosen["passed"] or chosen["outcome"] != finding[KEYS[side]]:
        reason = f" pytest reports: {shorten(chosen['problem'])}" if chosen["problem"] else ""
        raise ValueError(f"The test does not repeat the recorded result on the {side} commit. Nothing was saved.{reason}")
    if other["passed"]:
        raise ValueError(f"A simple test would also pass on the {OPPOSITE[side]} commit, so it cannot keep this "
                         "difference. Nothing was saved.")
    if not other["failed"] or other["outcome"] != finding[KEYS[OPPOSITE[side]]]:
        reason = f" pytest reports: {shorten(other['problem'])}" if other["problem"] else ""
        raise ValueError(f"The test fails on the {OPPOSITE[side]} commit, but not for the recorded reason. "
                         f"Nothing was saved.{reason}")


def on_current_code(python, repo, report, results, directory, check):
    """Run the test on the code as it is now, unless it is one of the two commits."""
    current = uncommitted(repo) or subprocess.check_output(
        ["git", "-C", repo, "rev-parse", "HEAD"], env=environment(), text=True, timeout=15).strip()
    for side, key in (("new", "head"), ("old", "base")):
        if current == report[key]["sha"]:
            return results[side]
    tree = directory / "current"
    git_snapshot(repo, current, tree, environment())
    share(repo, [tree])
    return check(tree, "current")


def run(args):
    repo, side = args.repo, args.side
    report = last_report(repo)
    finding = choose(report, args.number)
    base, head = report["base"]["sha"], report["head"]["sha"]
    try:
        revisions(repo, base, head)
    except ValueError:
        raise ValueError("Git no longer has the commits of the last run. Run undertow try again.") from None
    python = interpreter(repo)
    with snapshots(repo, base, head) as snapshot, tempfile.TemporaryDirectory() as directory:
        trees = [snapshot["base"].path, snapshot["head"].path]
        share(repo, trees)
        origin, module = finding["test"].split("::")[0], finding["function"].split("::")[0]
        try:
            write = draft(finding, KEYS[side], parsed(trees, origin), parsed(trees, module))
            for test, path, taken in names(finding, project_files(repo)):
                target, source = path_in_snapshot(repo, path), write(test)
                if target.exists() and target.read_bytes() == source.encode():
                    print(f"{path} already keeps this result. Nothing was changed.")
                    return 0
                if not taken and not target.exists() and not any((tree / path).exists() for tree in trees):
                    break
        except Unwritable as reason:
            raise ValueError(f"Cannot write {called(finding)} as a simple test, because {reason}. "
                             "Nothing was saved.") from None

        def check(tree, name):
            return attempt(python, tree, name, path, test, source, finding)

        print("Checking the test on both versions.", flush=True)
        try:
            results = {name: check(tree, name) for name, tree in zip(KEYS, trees)}
            verify(**results, side=side, finding=finding)
            current = on_current_code(python, repo, report, results, Path(directory), check)
        except Unavailable as error:
            raise ValueError(f"{error}\nNothing was saved.") from None
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as stream:
        stream.write(source)
    other = OPPOSITE[side]
    call = f"{finding['function'].split('::')[1]}({shorten(finding['arguments'])})"
    result = finding[KEYS[other]]
    print(f"Saved {path}\n")
    print(*(f"  {line}".rstrip() for line in source.splitlines()), sep="\n")
    print(f"\nPasses on the {side} commit. Fails on the {other} one, where {call} {outcome(result)}.")
    if not current["passed"]:
        print(f"Your current code {outcome(current['outcome'])}, so this test fails until you change it."
              if current["outcome"] else "This test does not pass on your current code either.")
    return 0
