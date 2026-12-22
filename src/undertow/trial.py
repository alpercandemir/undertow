"""Compare a change with its starting point through the calls a project's own tests already make."""

import ast
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile

from .git import environment, snapshots, uncommitted
from .onboarding import commits
from .python import nearby
from .python.draft import Unwritable, draft
from .python.recorder import is_test, MAX_CALLS, NO_PYTEST
from .python.version_file import share

RECORDER = Path(__file__).parent / "python" / "recorder.py"
RUN_SECONDS = 600
NOT_STARTED = 4  # pytest.ExitCode.USAGE_ERROR, also used for a conftest.py that cannot be imported
MORE_REPEATS = 5  # for results that can differ by chance
REPEATED = 300  # tests to select by name
NEARBY_SECONDS = 10  # per function and commit
RECORDED, NEW_INPUTS = 20, 200  # per function
SHOWN = 10  # functions per group
EXAMPLES = 3  # different changes per function
WIDTH = 100
# Strongest evidence first. The report lists them in reverse, so what nobody noticed comes first.
GROUPS = {
    "caught": "Changed, and an existing test now fails",
    "new_test": "Changed, and covered by tests in this change",
    "missed": "Changed, and your tests still pass",
}


class Unavailable(ValueError):
    """The tests could not provide evidence on one commit."""


def files(tree):
    return {path.relative_to(tree) for path in tree.rglob("*") if path.is_file() or path.is_symlink()}


def with_tests(source, tests, destination):
    """Combine one commit's code with another commit's tests, so a change cannot weaken its own check."""
    shutil.copytree(source, destination, symlinks=True)
    for path in filter(is_test, files(source)):
        (destination / path).unlink()
    for path in filter(is_test, files(tests)):
        (destination / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tests / path, destination / path, follow_symlinks=False)
    return destination


def starting_point(repo, head, temporary):
    """Find where the work under review began: the main branch, or the previous commit when already on it.

    The commit before a temporary one is HEAD.
    """
    def git(*arguments):
        result = subprocess.run(["git", "-C", repo, *arguments], env=environment(), text=True,
                                capture_output=True, timeout=15)
        return result.stdout.strip() if not result.returncode else None

    if temporary:
        remote = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD") or ""
        if git("symbolic-ref", "--short", "HEAD") in ("main", "master", remote.removeprefix("origin/")):
            return f"{head}^"
    commit = git("rev-parse", "--verify", "--end-of-options", f"{head}^{{commit}}")
    for ref in ("refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master"):
        if commit and git("merge-base", ref, commit) not in (None, commit):
            return ref
    return f"{head}^"


def interpreter(repo):
    """Prefer the project's own environment, which already has its dependencies."""
    for name in (".venv", "venv"):
        if (repo / name / "bin" / "python").exists():
            return repo / name / "bin" / "python"
    return sys.executable


def without_pytest(python):
    if python == sys.executable:
        return ("There is no .venv in this project and no pytest beside Undertow, so run python3 -m venv .venv && "
                ".venv/bin/python -m pip install pytest and install your project's dependencies there too.")
    return f"Install pytest and your project's dependencies in {python.parents[1]}, then run undertow try again."


def record(python, tree, label, selection=()):
    """Run the tests in a disposable copy and return what they observed."""
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        project, output = work / "project", work / "calls.json"
        shutil.copytree(tree, project, symlinks=True)
        (work / "tmp").mkdir()
        env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "0",
               "HOME": str(work / "tmp"), "TMPDIR": str(work / "tmp"), "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONPATH": os.pathsep.join((str(project / "src"), str(project)))}
        with (work / "log").open("w+b") as log:
            command = [python, "-P", RECORDER, output, work / "tmp", *selection]
            with subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                  stderr=subprocess.STDOUT, start_new_session=True) as process:
                try:
                    process.wait(timeout=RUN_SECONDS)
                except BaseException as error:
                    os.killpg(process.pid, signal.SIGKILL)
                    if isinstance(error, subprocess.TimeoutExpired):
                        raise Unavailable(f"The tests ran longer than {RUN_SECONDS} seconds on {label}.") from None
                    raise
            if process.returncode == NO_PYTEST and not output.is_file():
                raise Unavailable(without_pytest(python))
            log.seek(0)
            printed = log.read().decode(errors="replace").strip()
        if not output.is_file():
            raise Unavailable("\n".join([f"The tests could not run on {label} with {python}",
                                         *printed.splitlines()[-5:]]))
        observed = json.loads(output.read_text())
        if observed["code"] == NOT_STARTED:
            observed["problems"].update([not_started(printed, project)])
        return observed


def not_started(printed, project):
    """Name what stopped pytest before it collected a test. It only prints this."""
    conftest = re.search(r"while loading conftest '(.+)'", printed)
    lines = printed.splitlines() or ["It gave no reason."]
    reason = next((line for line in reversed(lines) if "error" in line.lower()), lines[-1])
    return os.path.relpath(conftest[1], project) if conftest else "pytest", reason.removeprefix("E ").strip()[:300]


def counterpart(name, before, after):
    """Find the function that one test calls instead of an old one. It may have moved to another file."""
    if name in after:
        return name
    moved = [other for other in after if other not in before and other.split("::")[1] == name.split("::")[1]]
    return moved[0] if len(moved) == 1 else None


def by_thread(calls):
    """Separate the calls of each kind of thread. Sort those outside the main thread, where chance decides the order."""
    found = {}
    for *call, thread in calls:
        found.setdefault(thread, []).append(call)
    return {thread: sorted(own, key=lambda call: str(call[0])) if thread else own for thread, own in found.items()}


def same_inputs(calls, others):
    """Give each call one with equal inputs, because threads can overtake each other. The rest keeps its order."""
    waiting = {}
    for call in others:
        waiting.setdefault(call[0], []).append(call)
    found = [waiting[call[0]].pop(0) if waiting.get(call[0]) else None for call in calls]
    rest = (call for left in waiting.values() for call in left)
    return [call or next(rest, None) for call in found]


def aligned(base, head):
    """Give each call that a test made on the old commit its place and the call to compare it with, if there is one."""
    for test, functions in base["calls"].items():
        others = head["calls"].get(test, {})
        for name, calls in functions.items():
            other = counterpart(name, functions, others)
            moved = {"moved_to": other.split("::")[0]} if other not in (name, None) else {}
            old, new = by_thread(calls), by_thread(others.get(other, []))
            gone, added = [thread for thread in old if thread not in new], [thread for thread in new if thread not in old]
            for thread, own in old.items():
                # The change may have renamed the function that a thread runs.
                partner = added[0] if [thread] == gone and len(added) == 1 else thread
                answers = new.get(partner, [])
                answers = same_inputs(own, answers) if thread or partner else [*answers, *[None] * len(own)]
                for index, (call, answer) in enumerate(zip(own, answers)):
                    yield {"function": name, "test": test, "thread": thread, "index": index, **moved}, call, answer


def pairs(base, head):
    """Match the calls each test made with equal inputs on both commits."""
    for place, (arguments, before, cut), answer in aligned(base, head):
        if answer and arguments == answer[0]:
            yield {**place, "arguments": arguments, "before": before, "after": answer[1]}, cut or answer[2]


def beyond_limit(base, head):
    """Find functions that one test calls more often than the recorder writes down."""
    for test, functions in base["omitted"].items():
        for name, count in functions.items():
            yield {"function": name, "test": test, "calls": count, "reason": "too_many_calls"}


def stops(test, problems):
    """Tell whether a test has a problem, or the file or folder that holds it."""
    return any(test[:end.start()] in problems for end in re.finditer("::|/|$", test))


def unmatched(base, head):
    """Find old calls that have no equal call on the new commit, in tests that both commits complete."""
    for place, (arguments, before, _), answer in aligned(base, head):
        test = place["test"]
        if not head["tests"] or stops(test, base["problems"]) or stops(test, head["problems"]):
            continue  # The output lists these tests.
        if answer is None:
            yield {**place, "calls": 1, "reason": "not_called"}
        elif arguments != answer[0]:
            yield {**place, "calls": 1, "reason": "input_changed", "before": (arguments, before),
                   "after": tuple(answer[:2])}


def inputs(observed, item):
    """List what one test passed to one function in one kind of thread."""
    calls = by_thread(observed["calls"].get(item["test"], {}).get(item["function"], []))
    return [arguments for arguments, *_ in calls.get(item["thread"], [])]


def differences(base, head, source):
    """Equal inputs with different results are candidates. A result that was cut short cannot count as the same."""
    same, changed, cut = 0, [], []
    for call, short in pairs(base, head):
        if call["before"] == call["after"]:
            if short:
                place = {name: call[name] for name in ("function", "test", "thread", "index")}
                cut.append({**place, "calls": 1, "reason": "result_too_large"})
            else:
                same += 1
            continue
        group = ("new_test" if source == "new" else
                 "caught" if head["tests"].get(call["test"]) == "failed" else "missed")
        changed.append({"group": group, **call})
    return same, changed, cut


def by_chance(item):
    """Threads can overtake each other, or only the order differs. 12 and 21 cost time too, but nothing gets hidden."""
    return item["thread"] is not None or sorted(item["before"]) == sorted(item["after"])


def selected(tests, after):
    """Choose what to run again. Select a whole file when it has a test that only one commit knows.

    pytest runs nothing if it cannot find one of the tests, and a command line cannot hold thousands of names.
    """
    whole = {test.split("::")[0]: None for test in tests if test not in after["tests"] or len(tests) > REPEATED}
    return [*whole, *(test for test in tests if test.split("::")[0] not in whole)]


def compare(python, old, new, source, selection=()):
    """Observe both trees, then repeat only the tests that showed a difference."""
    def observe(tests):
        return record(python, old, "the old commit", tests), record(python, new, "the new commit", tests)

    def repeat(items):
        return observe(selected({item["test"]: None for item in items}, after)) if items else ({"calls": {}},) * 2

    def confirmed(items, again):
        seen = {tuple(item.items()) for item in differences(*again, source)[1]} if items else ()
        return [item for item in items if tuple(item.items()) in seen]

    before, after = observe(selection)
    same, candidates, cut = differences(before, after, source)
    alone = list(unmatched(before, after))
    again = repeat(candidates + alone)
    changed = confirmed(candidates, again)
    # A call belongs in the report only if its inputs do not vary by themselves.
    skipped = [item for item in alone if all(inputs(first, item) == inputs(second, item)
                                             for first, second in zip((before, after), again))]
    # Two items have only two orders, and two threads too, so the same difference can appear twice by chance.
    doubtful = [item for item in changed if by_chance(item)]
    for _ in range(MORE_REPEATS):
        doubtful = confirmed(doubtful, repeat(doubtful))
    changed = [item for item in changed if item in doubtful or not by_chance(item)]
    return before, after, {"same": same, "changed": changed, "skipped": [*skipped, *cut, *beyond_limit(before, after)],
                           "varied": len(candidates) + len(alone) - len(changed) - len(skipped)}


def stopped(before, after):
    """List tests that passed on the old commit and cannot pass on the new one."""
    return [{"test": test, "reason": reason} for test, reason in after["problems"].items()
            if test not in before["problems"] and before["tests"].get(test) in ("passed", None)]


def failing(observed):
    """List tests that fail on both commits, for example without a dependency. They show little or nothing."""
    found = {}
    for before, after in observed:
        for test, reason in after["problems"].items():
            if test in before["problems"]:
                found.setdefault(test, reason)
    return [{"test": test, "reason": reason} for test, reason in found.items()]


def functions(path):
    """Map each function to its executable source. Comments and docstrings do not change behavior."""
    found = {}

    def visit(body, prefix):
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if ast.get_docstring(node, clean=False) is not None:
                    node.body = node.body[1:]
                found.setdefault(prefix + node.name, []).append(ast.dump(node))

    try:
        visit(ast.parse(path.read_bytes()).body, "")
    except (OSError, SyntaxError, ValueError):
        pass
    return found


def not_run(old, new, executed):
    """Name changed functions that no test reached on the new commit."""
    for path in sorted(files(new)):
        if path.suffix == ".py" and not is_test(path):
            before = functions(old / path)
            for name, source in functions(new / path).items():
                if source != before.get(name) and [path.as_posix(), name] not in executed:
                    yield f"{path.as_posix()}::{name}"


def compute(python, source, name, inputs):
    """Run extracted code alone. It has no project, no imports and nothing but literal arguments."""
    with tempfile.TemporaryDirectory() as directory:
        env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8", "PYTHONHASHSEED": "0",
               "PYTHONDONTWRITEBYTECODE": "1", "HOME": directory}
        try:
            result = subprocess.run([python, nearby.__file__], cwd=directory, env=env, text=True, capture_output=True,
                                    input=json.dumps({"source": source, "name": name, "inputs": inputs}),
                                    timeout=NEARBY_SECONDS)
        except subprocess.TimeoutExpired:
            raise nearby.Unsure(f"did not finish within {NEARBY_SECONDS} seconds") from None
    if result.returncode:
        raise nearby.Unsure("could not run on its own")
    return json.loads(result.stdout)


def try_nearby(python, old, new, function, calls, used):
    """Compare one function on inputs close to its recorded calls. Return how many were tried and what changed.

    old and new are the files that hold the function on each commit.
    """
    name = function.split("::")[1]
    try:
        sources = [nearby.extract(ast.parse(path.read_bytes()), name) for path in (old, new)]
    except (OSError, SyntaxError, RecursionError):
        raise nearby.Unsure("could not be read") from None
    if sources[0] == sources[1]:
        return 0, []
    recorded = [text for text in calls if text is not None and nearby.parse(text)][:RECORDED]
    if not recorded:
        raise nearby.Unsure("was never called with plain values only")
    inputs = {}
    for text, origin in nearby.vary(recorded, nearby.constants(sources)):
        if text not in used and len(inputs) < NEW_INPUTS:
            inputs.setdefault(text, origin)

    def observe(texts):
        return [compute(python, source, name, texts) for source in sources]

    # The extracted code must first give the results that the tests received.
    before, after = observe([*recorded, *inputs])
    if any((calls[text]["before"], calls[text]["after"]) != pair for text, pair in zip(recorded, zip(before, after))):
        raise nearby.Unsure("gave the tests a different result than it gives on its own")
    changed = [{**calls[inputs[text]], "group": "nearby", "arguments": text, "before": left, "after": right}
               for text, left, right in zip(inputs, before[len(recorded):], after[len(recorded):]) if left != right]
    if changed:
        again = zip(changed, *observe([item["arguments"] for item in changed]))
        changed = [item for item, left, right in again if (item["before"], item["after"]) == (left, right)]
    return len(inputs), changed


def beyond_tests(python, old, new, observed, reported):
    """Try new inputs in changed functions that have no side effects. Explain each changed one left out."""
    calls, used = {}, {}
    for runs in observed:
        for run in runs:
            for functions_called in run["calls"].values():
                for function, records in functions_called.items():
                    used.setdefault(function, set()).update(arguments for arguments, *_ in records)
        for call, _ in pairs(*runs):
            calls.setdefault(call["function"], {}).setdefault(call["arguments"], call)
    tried, changed, skipped = {}, [], {}
    for function in sorted(calls.keys() - reported):
        path, name = function.split("::")
        moved = next(iter(calls[function].values())).get("moved_to", path)
        try:
            count, found = try_nearby(python, old / path, new / moved, function, calls[function], used[function])
        except nearby.Unsure as reason:
            if functions(old / path).get(name) != functions(new / moved).get(name):
                skipped[function] = str(reason)
            continue
        if count:
            tried[function] = count
            changed += found
    return {"tried": tried, "changed": len(changed), "skipped": skipped}, changed


def distinct(changed):
    """Show each behavior once, under the strongest thing the tests say about it."""
    findings = {}
    for item in sorted(changed, key=lambda item: list(GROUPS).index(item["group"])):
        key = item["function"], item["arguments"], item["before"], item["after"]
        findings.setdefault(key, item)
    return list(findings.values())


def not_compared(skipped):
    """Collect calls without a full comparison by function and reason. Put those whose result also differs first."""
    def differs(item):
        return "after" in item and item["before"][1] != item["after"][1]

    grouped = {}
    for item in sorted({tuple(item.items()): item for item in skipped}.values(), key=differs, reverse=True):
        grouped.setdefault((item["function"], item["reason"]), []).append(item)
    found = []
    for (function, reason), items in grouped.items():
        found.append({"function": function, "reason": reason, "calls": sum(item["calls"] for item in items),
                      "test": items[0]["test"]})
        if reason == "input_changed":
            for side in ("before", "after"):
                found[-1][side] = dict(zip(("arguments", "result"), items[0][side]))
    return found


def label(function):
    path, name = function.split("::")
    parts = Path(path).with_suffix("").parts
    return ".".join([*(part for part in parts[parts[0] == "src":] if part != "__init__"), name])


def core(before, after):
    """Locate the part that differs."""
    start = len(os.path.commonprefix([before, after]))
    end = len(os.path.commonprefix([before[start:][::-1], after[start:][::-1]]))
    return start, end


def shorten(text, start=0, end=0):
    """Fit a value on one line around the part that differs."""
    if len(text) <= WIDTH:
        return text
    first, last = max(0, start - 30), len(text) - max(0, end - 30)
    middle = text[first:last]
    clipped = len(middle) > WIDTH
    return "…" * bool(first) + middle[:WIDTH] + "…" * (clipped or last < len(text))


def grouped_changes(findings):
    """Collect calls by function, then by the part of the result that differs."""
    grouped = {}
    for finding in findings:
        before, after = finding["before"], finding["after"]
        start, end = core(before, after)
        change = before[start:len(before) - end], after[start:len(after) - end]
        grouped.setdefault(finding["function"], {}).setdefault(change, []).append((finding, start, end))
    return grouped


def number(differences):
    """Number the findings in the order the output shows them. The report keeps the numbers for undertow keep."""
    count = 0
    for group in (*reversed(GROUPS), "nearby"):
        grouped = grouped_changes(item for item in differences if item["group"] == group)
        for changes in list(grouped.values())[:SHOWN]:
            for members in list(changes.values())[:EXAMPLES]:
                count += 1
                members[0][0]["number"] = count


def show(findings):
    grouped = grouped_changes(findings)
    for function, changes in list(grouped.items())[:SHOWN]:
        for members in list(changes.values())[:EXAMPLES]:
            finding, start, end = members[0]
            nearby_input = finding["group"] == "nearby"  # No test shows this call, so print all of it.
            arguments = finding["arguments"] if nearby_input else shorten(finding["arguments"] or "")
            arguments = "" if finding["arguments"] is None else f"({arguments})"
            origin = "close to a call in" if nearby_input else "seen in"
            moved = f", now in {finding['moved_to']}" if "moved_to" in finding else ""
            print(f"\n{finding['number']:>3}  {label(function)}{arguments}{moved}\n"
                  f"     before  {shorten(finding['before'], start, end)}\n"
                  f"     after   {shorten(finding['after'], start, end)}\n     {origin} {shorten(finding['test'])}")
            if len(members) > 1:
                print(f"     and {len(members) - 1} more call{'s' * (len(members) > 2)} with the same change")
        if (others := len(changes) - EXAMPLES) > 0:
            print(f"\n     {label(function)} also changed in {others} other way{'s' * (others != 1)}")
    if len(grouped) > SHOWN:
        print(f"\n     {len(grouped) - SHOWN} more functions changed")


def called(side, other):
    """Write a call and its result on one line, around the part of the input that differs."""
    result, (mine, others) = side["result"], (item["arguments"] or "" for item in (side, other))
    return (f"({shorten(mine, *core(mine, others))}) " + "gives " * (not result.startswith(("raises ", "yields ")))
            + shorten(result))


def explain(item):
    """Say in a few words why calls could not be fully compared."""
    count = item["calls"]
    calls = f"{label(item['function'])}  {count} call{'s' * (count != 1)}"
    if item["reason"] == "not_called":
        return f"{calls} {'is' if count == 1 else 'are'} no longer made, for example in {shorten(item['test'])}"
    if item["reason"] == "too_many_calls":
        return f"{calls} came after the first {MAX_CALLS} in the same test"
    if item["reason"] == "result_too_large":
        return f"{calls} gave a result too large to read to its end. The part that was read is the same."
    before, after = item["before"], item["after"]
    return f"{calls} got a different input\n     before  {called(before, after)}\n     after   {called(after, before)}"


def listed(title, lines):
    if lines:
        print(f"\n{title}\n")
        print(*(f"  {line}" for line in lines[:SHOWN]), sep="\n")
        if len(lines) > SHOWN:
            print(f"  and {len(lines) - SHOWN} more")


def display(report):
    for group in reversed(GROUPS):
        if members := [item for item in report["differences"] if item["group"] == group]:
            print(f"\n{GROUPS[group]}")
            show(members)
    if members := [item for item in report["differences"] if item["group"] == "nearby"]:
        print("\nChanged for inputs your tests do not use")
        show(members)
    seen = {item["test"] for item in report["differences"]}
    listed("Existing tests that no longer pass",
           [f"{item['test']}  {shorten(item['reason'])}" for item in report["stopped"] if item["test"] not in seen])
    listed("Tests that fail on both versions, so they can hide a change",
           [f"{item['test']}  {shorten(item['reason'])}" for item in report["failing"]])
    listed("Changed, but no test reached it", [label(name) for name in report["not_run"]])
    listed("Not fully compared, so a change can hide here", [explain(item) for item in report["not_compared"]])
    for path in report["version_files"]["missing"]:
        if any(Path(path).stem in item["reason"] for item in (*report["stopped"], *report["failing"])):
            print(f"\n{path} does not exist. Your build tool writes it and no commit contains it. Install the project "
                  "from this folder, for example with uv sync or pip install --editable ., then run undertow try again.")
    same, changed, varied, skipped = (report["calls"][name] for name in ("same", "changed", "varied", "not_compared"))
    tried, new = report["nearby"]["tried"], report["nearby"]["changed"]
    print()
    if changed:
        print(f"{same + changed} call{'s' * (same + changed != 1)} compared · {same} same · {changed} changed"
              + f" · {skipped} not fully compared" * bool(skipped))
    elif same:
        print(f"No difference in the {same} call{'s' * (same != 1)} "
              + (f"that Undertow could compare. {skipped} more {'was' if skipped == 1 else 'were'} not fully compared."
                 if skipped else "your tests make.")
              + " Other inputs may still differ." * (not new))
    elif report["status"] == "unavailable":
        print("No test ran on both commits, so there is nothing to compare." if not report["tests"] else
              "Undertow could fully compare none of the calls your tests make. The list above says why." if skipped else
              "Your tests ran, but none called the project's code in a way Undertow could compare.")
    if tried:
        print(f"{sum(tried.values())} new inputs tried in {len(tried)} function{'s' * (len(tried) != 1)} without side "
              f"effects · {new} changed")
    if untried := len(report["nearby"]["skipped"]):
        print(f"{untried} changed function{'s' * (untried != 1)} got no new inputs. The report says why.")
    if changed or new:
        print("A change is not always a bug. You decide which ones you meant.")
    if varied:
        print(f"{varied} call{'s' * (varied != 1)} varied between runs and {'was' if varied == 1 else 'were'} left out.")


def parsed(trees, path):
    """Read one file from every commit that has it."""
    found = []
    for tree in trees:
        with contextlib.suppress(OSError, SyntaxError, ValueError, RecursionError):
            found.append(ast.parse((tree / path).read_bytes()))
    return found


def keepable(differences, trees):
    """Return the first number that undertow keep can write as a test for either side."""
    for item in sorted((item for item in differences if "number" in item), key=lambda item: item["number"]):
        with contextlib.suppress(Unwritable):
            for side in ("before", "after"):
                draft(item, side, [], parsed(trees, item["function"].split("::")[0]))
            return item["number"]
    return None


def save(repo, report):
    parent = repo / ".undertow"
    if not parent.exists():
        parent.mkdir()
        (parent / ".gitignore").write_text("*\n")
    path = Path(tempfile.mkdtemp(prefix="try-", dir=parent)) / "report.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return path


def run(args):
    automatic = args.against is None and args.head is None
    temporary = uncommitted(args.repo) if automatic else None
    args.head = temporary or args.head or "HEAD"
    args.against = args.against or starting_point(args.repo, args.head, temporary)
    base, head = commits(args, warn=not automatic)
    python = interpreter(args.repo)
    if temporary:
        print("Uncommitted work is included. The head above is a temporary commit of your working tree.")
    with snapshots(args.repo, base, head) as trees, tempfile.TemporaryDirectory() as directory:
        old, new = trees["base"].path, trees["head"].path
        shared, missing = share(args.repo, (old, new))
        for path in shared:
            print(f"{path} is generated and not committed. Both versions use the copy in your working tree.")
        print("Running your tests on both versions.", flush=True)
        before, after, result = compare(python, old, with_tests(new, old, Path(directory) / "new"), "existing")
        results, executed, observed = [result], after["executed"], [(before, after)]
        added = [str(path) for path in sorted(filter(is_test, files(new))) if path.suffix == ".py"
                 and path.name != "conftest.py"
                 and (not (old / path).is_file() or (old / path).read_bytes() != (new / path).read_bytes())]
        if added:
            earlier, latest, result = compare(python, with_tests(old, new, Path(directory) / "old"), new, "new", added)
            results.append(result)
            executed += latest["executed"]
            observed.append((earlier, latest))
        changed = [item for result in results for item in result["changed"]]
        same = sum(result["same"] for result in results)
        skipped = not_compared(item for result in results for item in result["skipped"])
        extra, beyond = beyond_tests(python, old, new, observed, {item["function"] for item in changed})
        report = {"schema_version": 1, "kind": "observed_calls", "status": "unavailable",
                  "base": {"sha": base}, "head": {"sha": head, "uncommitted": bool(temporary)},
                  "version_files": {"shared": shared, "missing": missing},
                  "tests": len(before["tests"]),
                  "calls": {"same": same, "changed": len(changed),
                            "varied": sum(result["varied"] for result in results),
                            "not_compared": sum(item["calls"] for item in skipped)},
                  "nearby": extra,
                  "differences": distinct(changed) + beyond, "stopped": stopped(before, after),
                  "failing": failing(observed),
                  "not_run": list(not_run(old, new, executed)), "not_compared": skipped}
        number(report["differences"])
        example = keepable(report["differences"], (old, new))
    if changed or beyond or report["stopped"]:
        report["status"] = "observed_difference"
    elif same:
        report["status"] = "no_observed_difference"
    path = save(args.repo, report)
    display(report)
    print(f"Report: {path}")
    if example:
        print(f"\nKeep one as a test: undertow keep old {example} or undertow keep new {example}")
    return int(report["status"] == "unavailable")
