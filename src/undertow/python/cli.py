"""Find a reproducible behavior difference across Python revisions."""

import argparse
import json
import keyword
from pathlib import Path
import subprocess
import sys
import tarfile

from ..coordinator import Replay, replay
from ..git import SHA, modified_paths, snapshots
from ..protocol import Adapter, ProtocolError
from ..reports import FindingID, add_finding_limit, check_behavior_report, coverage, select_finding, summary
from .evidence import evidence_id, expectation, report_cases, report_finding
from .runtime import invocation

WORKER = [sys.executable, "-IB", Path(__file__).with_name("worker.py")]


def probe_command(probe, modules):
    return [*WORKER, "--probe", probe.absolute(), *(arg for name in modules for arg in ("--module", name))]


def compare(repo, base, head, probe, modules, limit, *, repeats=2):
    try:
        with snapshots(repo, base, head) as trees:
            if probe:
                command = probe_command(probe, modules)
            else:
                changes = trees["base"].path.parent / "modified"
                changes.write_bytes(modified_paths(repo, base, head))
                command = [*WORKER, "--base-tree", trees["base"].path, "--changes", changes]
            result = replay(Adapter(command), trees, limit=limit, repeats=repeats, evidence_id=evidence_id)
            if not result.comparisons:
                result.notes.append("No supported changed Python function was found.")
    except ProtocolError as error:
        result = Replay(notes=[str(error).removeprefix("unavailable: ")])
    except (OSError, tarfile.TarError, subprocess.SubprocessError):
        result = Replay(notes=["Could not prepare or compare the Git snapshots."])
    metadata = {}
    if probe and result.comparisons:
        metadata["probe_sha256"] = result.comparisons[0]["scenario"]["definition"]["probe_sha256"]
    records = list(report_cases(result.comparisons))
    report = {"schema_version": 2, "kind": "behavior", "status": result.status, **metadata,
              "max_findings": limit, "coverage": coverage(records), "cases": records,
              "base": {"sha": base}, "head": {"sha": head},
              "findings": [report_finding(finding) for finding in result.findings], "notes": result.notes}
    if probe:
        report["probe_modules"] = modules
    return report


def validate_modules(modules):
    if any(not part.isidentifier() or keyword.iskeyword(part)
           for name in modules for part in name.split(".")):
        raise ValueError("Use dotted Python import names for --probe-module.")
    return list(dict.fromkeys(modules))


def write_report(report, directory):
    markdown = summary(report, invocation)
    (directory / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (directory / "summary.md").write_text(markdown, encoding="utf-8")
    return markdown


def discover_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    add_finding_limit(parser)
    parser.add_argument("--probe", type=Path, help="Trusted Python file defining an alternative public API scenario.")
    parser.add_argument("--probe-module", action="append", default=[], metavar="MODULE",
                        help="Import name of a project module the probe uses. Repeat as needed.")
    args = parser.parse_args()
    try:
        if not all(SHA.fullmatch(sha) for sha in (args.base, args.head)):
            raise ValueError("Use full Git commit SHAs.")
        if bool(args.probe) != bool(args.probe_module):
            raise ValueError("Use --probe with at least one --probe-module.")
        args.probe_module = validate_modules(args.probe_module)
        args.output.mkdir(parents=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        report = compare(args.repo, args.base, args.head, args.probe, args.probe_module, args.max_findings)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(write_report(report, args.output), end="")
    return int(report["status"] == "unavailable")


def draft_main():
    parser = argparse.ArgumentParser(description="Export a standalone pytest test for a reviewed probe finding.")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--probe", required=True, type=Path)
    parser.add_argument("--finding", action=FindingID, help="Full evidence ID. Required for multiple findings.")
    parser.add_argument("--expect", choices=["base", "head"], required=True,
                        help="Revision whose reviewed result becomes the assertion.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        check_behavior_report(report)
        if report["status"] != "observed_difference":
            raise ValueError("Expected a behavior report with an observed difference.")
        finding = select_finding(report["findings"], args.finding)
        adapter = Adapter(probe_command(args.probe, report.get("probe_modules", [])))
        choice = expectation(report, finding, args.expect)
        draft = adapter.call("generate", expectation=choice)["draft"]
        with args.output.open("xb") as output:
            output.write(draft["source"].encode("utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")


def configured_probe(repo, config):
    from .discovery import load_probe

    probe = repo / config["python"]["probe"]
    modules = validate_modules(config["python"]["modules"])
    if not probe.is_file() or not probe.resolve().is_relative_to(repo):
        raise ValueError("Missing project probe")
    load_probe(probe)
    return probe, modules


def pytest_version():
    from importlib.metadata import PackageNotFoundError, version
    from importlib.util import find_spec

    try:
        release = version("pytest")
        if find_spec("pytest") and int(release.split(".")[0]) >= 8:
            return release
    except (PackageNotFoundError, ValueError):
        pass
    return None


def diagnose(repo, config):
    configured_probe(repo, config)
    if release := pytest_version():
        print(f"pytest {release} available for export.")
    else:
        print("Optional for replay. Install pytest 8+ in the Undertow environment for verification.")
