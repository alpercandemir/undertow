"""Put small bugs into real projects, one at a time, and count how many undertow try shows."""

import argparse
import ast
from itertools import accumulate
import json
import multiprocessing
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    from undertow import trial
    from undertow.python.recorder import is_test
except ModuleNotFoundError:  # The project's own environment runs only lines_run().
    trial = None

PROJECTS = {
    "click": ("pallets/click", "c88f333de440c5066ff563f784a6561f4713cf78", "src/click"),
    "sqlparse": ("andialbrecht/sqlparse", "7d5bbe37a381913c2e86c135833ce4329c642cd0", "sqlparse"),
    "boltons": ("mahmoud/boltons", "d31d821d56c8f7756af9c30a864077f2e5855321", "boltons"),
    "structlog": ("hynek/structlog", "3403c4e52671e1945ba2cd354f5b69589c17ef38", "src/structlog"),
}
SEED = 20261222
# Some bugs never end. Others break hundreds of tests, which only takes pytest longer, so repeat after a timeout.
SECONDS, RETRY_SECONDS, RETRY_JOBS = 25, 100, 2
SWAPS = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "is": "is not", "is not": "is",
         "in": "not in", "not in": "in"}
SUITES = {}  # what the worker processes need, by name
OPERATOR = re.compile(rb"[=!]=|[<>]=?|\bis\s+not\b|\bnot\s+in\b|\bis\b|\bin\b")


class Places(ast.NodeVisitor):
    """Collect edits that can change behavior. Annotations, overloads and docstrings cannot."""

    def __init__(self, source):
        self.source, self.found, self.statement = source, [], None
        self.starts = [0, *accumulate(map(len, source.splitlines(keepends=True)))]
        self.visit(ast.parse(source))

    def span(self, node):
        return (self.starts[node.lineno - 1] + node.col_offset,
                self.starts[node.end_lineno - 1] + node.end_col_offset)

    def add(self, kind, *edits):
        """Note the edit and the lines of its statement, without the statements inside it."""
        body = getattr(self.statement, "body", None)
        first = min([self.statement.lineno, *(item.lineno for item in getattr(self.statement, "decorator_list", []))])
        last = max(first, body[0].lineno - 1) if body else self.statement.end_lineno
        line = self.source.count(b"\n", 0, edits[0][0]) + 1
        self.found.append({"line": line, "kind": kind, "statement": [first, last], "edits": edits})

    def between(self, left, right):
        """Find the operator between two operands."""
        start, end = self.span(left)[1], self.span(right)[0]
        return start, self.source[start:end]

    def visit(self, node):
        outer = self.statement
        if isinstance(node, ast.stmt):
            self.statement = node
        super().visit(node)
        self.statement = outer

    def visit_FunctionDef(self, node):
        if any(ast.unparse(item).endswith("overload") for item in node.decorator_list):
            return
        node.returns = None
        for item in ast.walk(node.args):
            if isinstance(item, ast.arg):
                item.annotation = None
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_AnnAssign(self, node):
        if node.value:
            self.visit(node.value)

    def visit_If(self, node):
        if ast.unparse(node.test).endswith("TYPE_CHECKING"):
            for item in node.orelse:
                self.visit(item)
        else:
            self.negate(node)

    def negate(self, node):
        start, end = self.span(node.test)
        self.add("condition", (start, start, b"not ("), (end, end, b")"))
        self.generic_visit(node)

    visit_While = visit_IfExp = negate

    def visit_Compare(self, node):
        for left, right in zip([node.left, *node.comparators], node.comparators):
            start, text = self.between(left, right)
            sign = OPERATOR.search(text)
            swapped = SWAPS[b" ".join(sign[0].split()).decode()].encode()
            self.add("comparison", (start + sign.start(), start + sign.end(), swapped))
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        old, new = (b"and", b"or") if isinstance(node.op, ast.And) else (b"or", b"and")
        edits = []
        for left, right in zip(node.values, node.values[1:]):
            start, text = self.between(left, right)
            sign = re.search(rb"\b" + old + rb"\b", text)
            edits.append((start + sign.start(), start + sign.end(), new))
        self.add("and/or", *edits)
        self.generic_visit(node)

    def visit_Constant(self, node):
        if type(node.value) in (bool, int, float):
            new = repr(not node.value if type(node.value) is bool else node.value + 1).encode()
            self.add("boolean" if type(node.value) is bool else "number", (*self.span(node), new))


def choose(tree, code, count):
    """Pick the bugs before anything runs."""
    places = []
    for path in sorted((tree / code).rglob("*.py")):
        relative = path.relative_to(tree)
        if not is_test(relative):
            places += [{"file": relative.as_posix(), **place} for place in Places(path.read_bytes()).found]
    chosen = random.Random(SEED).sample(places, min(count, len(places)))
    return len(places), sorted(chosen, key=lambda bug: (bug["file"], bug["line"], bug["edits"]))


def inject(tree, bug):
    path = tree / bug["file"]
    source = path.read_bytes()
    for start, end, new in sorted(bug["edits"], reverse=True):
        source = source[:start] + new + source[end:]
    before, after = (ast.dump(ast.parse(text)) for text in (path.read_bytes(), source))
    assert before != after, bug
    old, new = (text.splitlines()[bug["line"] - 1].decode().strip() for text in (path.read_bytes(), source))
    path.write_bytes(source)
    return old, new


class Weaken(ast.NodeTransformer):
    """Still evaluate what a test asserts, but accept any result and any exception."""

    accept = 'with __import__("contextlib").suppress(Exception, __import__("pytest").fail.Exception): pass'

    def visit_Assert(self, node):
        return ast.Expr(node.test)

    def visit_Expr(self, node):
        """Keep only the arguments of self.assertEqual(...) or mock.assert_called_with(...)."""
        call = node.value
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr.startswith("assert") and "Raises" not in call.func.attr):
            node.value = ast.Tuple(call.args, ast.Load())
        return node

    def visit_With(self, node):
        self.generic_visit(node)
        if any("raises(" in ast.unparse(item).lower() for item in node.items):
            node.items[:0] = ast.parse(self.accept).body[0].items
        return node


def weaken(tree, destination):
    shutil.copytree(tree, destination, symlinks=True)
    for path in destination.rglob("*.py"):
        if is_test(path.relative_to(destination)):
            path.write_text(ast.unparse(Weaken().visit(ast.parse(path.read_bytes()))) + "\n", encoding="utf-8")
    return destination


def lines_run(output, temporary):
    """Run the tests the way Undertow does and note which lines of the project ran."""
    import pytest
    root, seen, events = f"{Path.cwd()}/", set(), sys.monitoring.events

    def line(code, number):
        if code.co_filename.startswith(root):
            seen.add((code.co_filename.removeprefix(root), number))
        return sys.monitoring.DISABLE

    sys.monitoring.use_tool_id(3, "lines")
    sys.monitoring.register_callback(3, events.LINE, line)
    sys.monitoring.set_events(3, events.LINE)
    code = pytest.main(["-q", "-p", "no:cacheprovider", "--continue-on-collection-errors", f"--rootdir={root}",
                        f"--basetemp={temporary}/pytest"])
    Path(output).write_text(json.dumps({"code": int(code), "lines": sorted(seen)}))


def executed(python, tree):
    recorder, trial.RECORDER = trial.RECORDER, __file__
    try:
        return set(map(tuple, trial.record(python, tree, "the clean commit")["lines"]))
    finally:
        trial.RECORDER = recorder


def place(call):
    """Identify a call. Newer versions of Undertow count the calls of each kind of thread separately."""
    return call["test"], call["function"], call.get("thread"), call["index"]


class Suite:
    """One version of a project's tests, with what it records on the clean commit."""

    def __init__(self, python, tree):
        self.python, self.tree = python, tree
        start = time.monotonic()
        self.before, again = (trial.record(python, tree, "the clean commit") for _ in range(2))
        self.seconds = round((time.monotonic() - start) / 2, 1)
        self.varying = {place(call) for call in trial.differences(self.before, again, "existing")[1]}
        self.unstable = {test for test in self.before["tests"].keys() | again["tests"].keys()
                         if self.before["tests"].get(test) != again["tests"].get(test)}

    def summary(self):
        return {"tests": len(self.before["tests"]), "failing": sorted(self.before["problems"]),
                "varying_calls": len(self.varying), "varying_tests": sorted(self.unstable), "seconds": self.seconds}

    def observe(self, bug):
        """Compare the clean commit with the bug through the code that undertow try uses."""
        with tempfile.TemporaryDirectory() as directory:
            new = shutil.copytree(self.tree, Path(directory) / "new", symlinks=True)
            inject(new, bug)
            try:
                before, after, result = trial.compare(self.python, self.tree, new, "existing")
            except trial.Unavailable as error:
                return {"tests": "fail", "shown": 0, "unavailable": str(error).splitlines()[0]}
            changed = [item for item in result["changed"] if place(item) not in self.varying]
            # All other files are equal on both sides, so nearby inputs cannot differ there.
            runs = [{"calls": {test: {name: found for name, found in calls.items()
                                      if name.startswith(f"{bug['file']}::")}
                               for test, calls in run["calls"].items()}} for run in (before, after)]
            nearby = trial.beyond_tests(self.python, self.tree, new, [runs],
                                        {item["function"] for item in changed})[1]
        failed = after["problems"].keys() - before["problems"].keys() - self.unstable
        found = {"tests": "fail" if failed else "pass", "shown": len(trial.distinct(changed)) + len(nearby)}
        if left_out := len(result["changed"]) - len(changed):
            found["left_out"] = left_out  # These calls also vary on the clean commit.
        if not changed and nearby:
            found["only_nearby"] = True
        for item in (changed or nearby)[:1]:
            start, end = trial.core(item["before"], item["after"])
            found["example"] = {"function": item["function"], "before": trial.shorten(item["before"], start, end),
                                "after": trial.shorten(item["after"], start, end)}
        return found


def reuse(python, tree, label, selection=(), record=trial and trial.record):
    """The clean commit gives the same result for every bug, so record all of its tests only once."""
    for suite in SUITES.values():
        if suite.tree == tree and not selection:
            return suite.before
    return record(python, tree, label, selection)


def observe(job):
    name, bug = job
    return SUITES[name].observe(bug)


def measure(name, repos, environments, count, jobs):
    repository, commit, code = PROJECTS[name]
    python = environments / name / "bin" / "python"
    with tempfile.TemporaryDirectory() as directory:
        clean = Path(directory).resolve() / "clean"
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", repos / f"{repository}.git", clean],
                       check=True)
        subprocess.run(["git", "-C", clean, "checkout", "-q", "--detach", commit], check=True)
        shutil.rmtree(clean / ".git")
        places, bugs = choose(clean, code, count)
        weak = weaken(clean, clean.with_name("weak"))
        lines = executed(python, clean)
        SUITES.clear()
        SUITES.update({"original": Suite(python, clean), "weak": Suite(python, weak)})
        work = [(tests, bug) for bug in bugs for tests in SUITES]
        found = [{"unavailable": True}] * len(work)
        for trial.RUN_SECONDS, workers in ((SECONDS, jobs), (RETRY_SECONDS, RETRY_JOBS)):
            open_jobs = [index for index, result in enumerate(found) if "unavailable" in result]
            # Forked processes share the recorded calls. Threads would wait for each other.
            with multiprocessing.get_context("fork").Pool(workers) as pool:
                for index, result in zip(open_jobs, pool.imap(observe, [work[index] for index in open_jobs])):
                    found[index] = result
        results = []
        for index, bug in enumerate(bugs):
            shutil.copy2(clean / bug["file"], clean / f"{bug['file']}.clean")
            before, after = inject(clean, bug)
            (clean / f"{bug['file']}.clean").replace(clean / bug["file"])
            first, last = bug["statement"]
            results.append({"file": bug["file"], "line": bug["line"], "kind": bug["kind"], "before": before,
                            "after": after,
                            "line_ran": any((bug["file"], line) in lines for line in range(first, last + 1)),
                            **dict(zip(SUITES, found[index * len(SUITES):]))})
        summaries = {tests: suite.summary() for tests, suite in SUITES.items()}
    return {"project": name, "repository": repository, "commit": commit, "places": places, **summaries,
            "bugs": results}


def table(projects):
    """Count the bugs that undertow try shows in each group."""
    for tests in ("original", "weak"):
        print(f"\n{tests} tests".ljust(18), "tests fail", "pass, line ran", "pass, never ran", sep="  ")
        for project in projects:
            groups = [[bug[tests]["shown"] > 0 for bug in project["bugs"] if test(bug)] for test in (
                lambda bug: bug[tests]["tests"] == "fail",
                lambda bug: bug[tests]["tests"] == "pass" and bug["line_ran"],
                lambda bug: bug[tests]["tests"] == "pass" and not bug["line_ran"])]
            print(project["project"].ljust(17), *(f"{sum(group):>3} / {len(group):<3}".center(14) for group in groups))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", required=True, type=Path, help="Directory with OWNER/NAME.git bare clones")
    parser.add_argument("--environments", required=True, type=Path, help="Directory with an environment per project")
    parser.add_argument("--output", required=True, type=Path, help="New JSON file")
    parser.add_argument("--projects", nargs="+", choices=PROJECTS, default=list(PROJECTS))
    parser.add_argument("--bugs", type=int, default=100, help="Bugs per project")
    parser.add_argument("--jobs", type=int, default=6, help="Comparisons at once")
    args = parser.parse_args()
    trial.record = reuse
    projects = []
    with args.output.open("x", encoding="utf-8") as stream:
        for name in args.projects:
            start = time.monotonic()
            projects.append(measure(name, args.repos.resolve(), args.environments.resolve(), args.bugs, args.jobs))
            print(name, f"{time.monotonic() - start:.0f} s", flush=True)
        json.dump({"python": sys.version.split()[0], "platform": sys.platform, "seed": SEED,
                   "seconds": [SECONDS, RETRY_SECONDS],
                   "projects": projects}, stream, indent=1)
        stream.write("\n")
    table(projects)


if __name__ == "__main__":
    lines_run(*sys.argv[1:]) if trial is None else main()
