"""Review a branch against its merge base and keep a verified pytest test."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from ..coordinator import verify_and_save
from ..git import revisions, snapshots
from ..protocol import Adapter
from ..reports import (FindingID, add_finding_limit, check_behavior_report, choose_expectation, choose_finding,
                       coverage_lines, select_finding, status_message)
from .cli import compare, probe_command, validate_modules, write_report
from .evidence import expectation
from .runtime import invocation


def display(report):
    print(status_message(report["status"]), *coverage_lines(report), *report["notes"], sep="\n")
    for number, finding in enumerate(report["findings"], 1):
        print(f"Finding {number} · Evidence ID: {finding['evidence_id']}")
        if "case" in finding:
            print(f"Case: {finding['case']}")
        print(f"Input: {invocation(finding)}")
        for side in ("base", "head"):
            print(f"{side}: {json.dumps(finding[side], ensure_ascii=False)}")


def review(args):
    base, head = revisions(args.repo, args.against, args.head)
    if args.output:
        output = args.output.resolve()
        output.mkdir(parents=True)
    else:
        parent = Path(".undertow").resolve()
        parent.mkdir(exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="review-", dir=parent))
    evidence = output / "replay"
    print(f"Review {base[:8]} → {head[:8]}\nEvidence directory: {output}", flush=True)
    evidence.mkdir()
    report = compare(args.repo, base, head, args.probe, args.probe_module, args.max_findings)
    write_report(report, evidence)
    check_behavior_report(report)
    display(report)
    if not report["findings"] and args.finding is None:
        return int(report["status"] == "unavailable")
    if args.expect is None and args.finding is None:
        return 0
    evidence_id = args.finding
    if args.expect == "ask" and evidence_id is None and len(report["findings"]) > 1:
        evidence_id = choose_finding(report["findings"])
        if evidence_id is None:
            return 0
    finding = select_finding(report["findings"], evidence_id)
    if len(report["findings"]) > 1:
        print(f"Selected {invocation(finding)} · {finding['evidence_id']}")
    expect = choose_expectation(args.expect)
    if expect is None:
        return 0

    adapter = Adapter([*probe_command(args.probe, args.probe_module), "--logs", output])
    choice = expectation(report, finding, expect)
    draft = adapter.call("generate", expectation=choice)["draft"]
    destination = output / "test_undertow_regression.py"
    with snapshots(args.repo, base, head) as trees:
        record = verify_and_save(adapter, trees, choice, draft, destination)
    print(f"pytest: base {record['base']} · head {record['head']}")
    if not record["verified"]:
        print(f"Verification failed. See pytest-base.log and pytest-head.log in {output}.", file=sys.stderr)
        return 1
    print(f"Verified test: {destination}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."), help="Trusted Git repository (default: current).")
    parser.add_argument("--against", required=True, help="Base branch, tag, or commit.")
    parser.add_argument("--head", default="HEAD", help="Branch, tag, or commit to review (default: HEAD).")
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--probe-module", action="append", required=True, metavar="MODULE")
    add_finding_limit(parser)
    parser.add_argument("--finding", action=FindingID, help="Full evidence ID to export from this comparison.")
    parser.add_argument("--expect", choices=("base", "head", "ask"), default="ask" if sys.stdin.isatty() else None,
                        help="Export the chosen outcome. Interactive reviews ask after showing both results.")
    parser.add_argument("--output", type=Path, help="New output directory (default: a fresh run under .undertow/).")
    args = parser.parse_args()
    try:
        args.probe_module = validate_modules(args.probe_module)
    except ValueError as error:
        parser.error(str(error))
    try:
        return review(args)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")
