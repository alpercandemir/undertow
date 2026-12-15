"""Identify the actual result at the generated assertion on one revision."""

import hashlib
import json
import os
from pathlib import Path
import sys

from ..git import path_in_snapshot
from .export import ASSERTION, generate
from .runtime import loaded_from_snapshot, use_snapshot


class ModuleNotLoaded(ValueError):
    """A declared module could not be attributed to the snapshot."""


def run_test(test, modules, compares_exceptions, *, placed=False):
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    import pytest

    root = Path.cwd()
    use_snapshot(root, verifying=True)

    if placed:
        # Exercise ordinary repository-root discovery and project configuration.
        # Do not make src/ importable unless the project itself does so.
        sys.path[:2] = [str(root)]

    class Result:
        call = None
        actual_json = None

        def __init__(self):
            self.phases = []

        @pytest.hookimpl(trylast=True)
        def pytest_collection_modifyitems(self, items):
            if placed:
                items[:] = [item for item in items if item.path == test and item.name == ASSERTION]

        def pytest_runtest_logreport(self, report):
            self.phases.append((report.when, "xfail" if hasattr(report, "wasxfail") else report.outcome))

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_makereport(self, item, call):
            if call.when == "call":
                if call.excinfo is None:
                    self.call = "pass"
                elif call.excinfo.errisinstance(AssertionError):
                    frame = call.excinfo.traceback[-1]
                    if (Path(frame.path).resolve() == test and frame.name == ASSERTION
                            and "observed" in frame.locals):
                        actual = frame.locals["observed"]
                        if not compares_exceptions:
                            actual = {"returned": actual}
                        # Teardown may mutate even nested values in the probe's return.
                        self.actual_json = json.dumps(actual, allow_nan=False)
                        self.call = "fail"

    result = Result()
    options = [] if placed else ["--noconftest", "-c", os.devnull, "--import-mode=importlib",
                                  str(test) + "::" + ASSERTION]
    code = pytest.main(["-q", "--assert=plain", "-p", "no:cacheprovider", *options], plugins=[result])
    if not all(loaded_from_snapshot(module, root) for module in modules):
        raise ModuleNotLoaded("A declared project module did not load from this revision.")
    outcome = {("pass", 0): "passed", ("fail", 1): "failed"}.get((result.call, code))
    if not outcome or result.phases != [("setup", "passed"), ("call", outcome), ("teardown", "passed")]:
        raise ValueError("Expected a clean pass or a failure at the generated assertion.")
    return result.call, json.loads(result.actual_json) if result.call == "fail" else None


def verify(args, revision, expectation, draft):
    finding = expectation["finding"]
    if draft != generate(args.probe, expectation, adopt=args.adopt)["draft"]:
        raise ValueError("The draft differs from the generated assertion.")
    test = args.request.resolve().parent / "test_undertow_regression.py"
    data = draft["source"].encode("utf-8")
    if args.placement:
        if not args.adopt or args.placement.is_absolute() or ".." in args.placement.parts:
            raise ValueError("Unsafe placement")
        test = path_in_snapshot(Path.cwd(), args.placement)
    with test.open("xb") as stream:
        stream.write(data)
    if args.logs:
        side = "base" if revision == finding["base"]["revision"] else "head"
        with (args.logs / f"pytest-{side}.log").open("wb") as log:
            os.dup2(log.fileno(), 1)
            os.dup2(log.fileno(), 2)
    compares_exceptions = any("raised" in finding[side]["observation"] for side in ("base", "head"))
    outcome, actual = run_test(test, args.module, compares_exceptions, placed=bool(args.placement))
    if test.is_symlink() or not test.is_file() or test.stat().st_size != len(data) or test.read_bytes() != data:
        raise ValueError("The draft changed during verification.")
    proof = {"revision": revision, "evidence_id": finding["evidence_id"], "assertion_id": ASSERTION,
             "draft_sha256": hashlib.sha256(data).hexdigest(), "status": "pass"}
    if outcome == "fail":
        proof.update(status="assertion_failed", actual=actual)
    return proof


def legacy_main():
    test = Path(sys.argv[1]).resolve()
    record = Path(sys.argv[2])
    observation = json.loads(sys.argv[3])
    try:
        outcome, actual = run_test(test, sys.argv[4:], observation["compares_exceptions"])
    except ModuleNotLoaded as error:
        print(error, file=sys.stderr)
        return 2
    except ValueError:
        return 1
    if outcome == "fail" and json.dumps(actual, sort_keys=True) != json.dumps(observation["outcome"], sort_keys=True):
        return 1
    record.write_text(json.dumps(outcome), encoding="utf-8")
    return 0
