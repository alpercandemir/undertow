"""Installed review and export using the checkout report formats."""

import json
from pathlib import Path
import shlex
import tempfile

from . import evidence
from .command import cli as command
from .command.config import plan
from .coordinator import verify_and_save
from .git import snapshots
from .javascript import cli as javascript
from .http import cli as http
from .protocol import Adapter
from .reports import choose_expectation, choose_finding, fingerprint, invocation_id, select_finding, status_message
from .onboarding import commits, settings, UsageError
from .python import cli as python
from .python.review import display as display_python


def destination(args):
    if args.output:
        args.output.mkdir(parents=True)
        return args.output.absolute()
    parent = args.repo / ".undertow"
    parent.mkdir(exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=args.command + "-", dir=parent))


def probe_for(repo, config):
    try:
        return python.configured_probe(repo, config)
    except (ValueError, SyntaxError, OSError):
        raise UsageError("Check the Python probe path, syntax, modules and cases.") from None


def review(args, config, overrides):
    base, head = commits(args)
    if "python" in config:
        probe, modules = probe_for(args.repo, config)
    output = destination(args)
    print(f"Evidence directory {output}", flush=True)
    if "python" in config:
        report = python.compare(args.repo, base, head, probe, modules, config.get("max_findings", 1),
                                repeats=config.get("repeats", 2))
        python.write_report(report, output)
    else:
        adapters = {"javascript": javascript, "command": command, "http": http}
        adapter = next(module for key, module in adapters.items() if key in config)
        report = adapter.report_at(args.repo, base, head, config)
        command.save_report(report, output)
    evidence.save(output, config, overrides, base, head)
    display(report)
    if report["findings"]:
        print("A reproducible difference may be intentional. Review both outcomes.")
        if report["kind"] not in ("command", "http"):
            next_step = ["undertow", "export", "--evidence", str(output), "--expect", "ask"]
            if args.repo != Path.cwd():
                next_step.extend(["--repo", str(args.repo)])
            if args.config:
                next_step.extend(["--config", str(args.config)])
            if args.against != "HEAD^" or args.head != "HEAD":
                next_step.extend(["--against", args.against, "--head", args.head])
            print(shlex.join(next_step))
    return int(report["status"] == "unavailable")


def display(report):
    if report["kind"] == "behavior":
        display_python(report)
    else:
        totals = report["coverage"]
        if not totals["attempted"]:
            print("Coverage unavailable. No completed attempts.")
        elif totals["comparable"] < totals["planned"]:
            print("Partial coverage. Check case reasons.")
        else:
            print("Complete coverage for the planned cases.")
        print(f"{report['scenario']['id']} · {status_message(report['status'])}")
        print(f"{totals['comparable']} comparable · {totals['attempted']} attempted · {totals['planned']} planned")
        for record in report["cases"]:
            if record["disposition"] not in ("unchanged", "confirmed_difference"):
                print(f"{record['case']['id']} · {record['disposition']} · {record['reason']}")
        for number, finding in enumerate(report["findings"], 1):
            case = finding["case"]
            print(f"Finding {number} · {case['id']} · Evidence ID: {finding['evidence_id']}")
            if "input" in case:
                print(f"Input: {json.dumps(case['input'])}")
            for side in ("base", "head"):
                print(f"{side}: {json.dumps(finding[side]['observation'])}")
        if report["kind"] in ("command", "http"):
            print("Replay evidence only. Native test export is unsupported.")


def export(args, *, prepared=None, probe_root=None):
    record, data, report = evidence.read(args.evidence)
    overrides = record["overrides"]
    config = prepared or settings(args, overrides)
    base, head = commits(args)
    if "command" in config or "http" in config:
        raise ValueError("Command and HTTP provide replay evidence only. Native test export is unsupported.")
    if record != evidence.receipt(config, overrides, data, base, head):
        raise ValueError("Stale configuration or revisions. Review these commits again.")
    if "python" in config:
        probe, modules = probe_for(probe_root or args.repo, config)
        adapter = Adapter(python.probe_command(probe, modules))
        workflow, = adapter.call("discover", revision=head)["suggestions"]
        filenames = "draft.py", "test_undertow_regression.py"
    else:
        adapter = Adapter(javascript.WORKER)
        workflow = plan(config)
        filenames = "draft.test.mjs", javascript.TEST
    evidence.validate(report, workflow, base, head)
    evidence_id = args.finding
    if args.expect == "ask":
        display(report)
        if evidence_id is None and len(report["findings"]) > 1:
            evidence_id = choose_finding(report["findings"])
            if evidence_id is None:
                return 0
    identify = fingerprint if "python" in config else invocation_id
    finding = select_finding(report["findings"], evidence_id, identify=identify)
    print(f"Selected {finding['evidence_id']}")
    side = choose_expectation(args.expect)
    if side is None:
        return 0
    if "python" in config and not args.draft_only and not python.pytest_version():
        raise ValueError("Install pytest 8+ in the Undertow environment or request --draft-only.")
    choice = (python.expectation(report, finding, side) if "python" in config
              else {"finding": finding, "side": side})
    draft = adapter.call("generate", expectation=choice)["draft"]
    output = destination(args)
    if args.draft_only:
        with (output / filenames[0]).open("xb") as stream:
            stream.write(draft["source"].encode())
        print(f"Unverified draft in {output}")
        return 0
    test = output / filenames[1]
    with snapshots(args.repo, base, head) as trees:
        record = verify_and_save(adapter, trees, choice, draft, test, include_proofs=True)
    print(f"base {record['base']} · head {record['head']}")
    if record["verified"]:
        print(f"Verified test {test}")
        return 0
    print(f"Verification failed. See {output / 'verification.json'}. No test saved.")
    return 1
