"""Checkout entry point for command replay."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from undertow.coordinator import replay
from undertow.git import revisions, snapshots
from undertow.protocol import Adapter
from undertow.reports import Once, coverage, fingerprint
from .config import load, plan


def report_for(repo, against, head_ref, config):
    return report_at(repo, *revisions(repo, against, head_ref), config)


def report_at(repo, base, head, config):
    adapter = Adapter([sys.executable, "-IB", Path(__file__).with_name("worker.py")])
    workflow = plan(config)
    limit, repeats = config.get("max_findings", 40), config.get("repeats", 2)
    # Bind public evidence to the definition without publishing commands or environment values.
    identity = {"id": config["name"], "definition_sha256": fingerprint(workflow["scenario"]["definition"])}

    def evidence_id(finding):
        return fingerprint(dict(finding, scenario=identity))

    with snapshots(repo, base, head) as trees:
        result = replay(adapter, trees, [workflow], limit=limit, repeats=repeats, evidence_id=evidence_id)

    return {"kind": "command", "schema_version": 1, "status": result.status, "base": base, "head": head,
            "scenario": identity, "repeats": repeats, "max_findings": limit,
            "timeout_ms": config.get("timeout_ms", 2000), "compare": config.get("compare", {}),
            "coverage": coverage(result.comparisons), "notes": result.notes,
            "cases": [dict(record, scenario=identity) for record in result.comparisons],
            "findings": [dict(finding, scenario=identity) for finding in result.findings]}


def summary(report):
    totals = report["coverage"]
    yield f"# {report['scenario']['id']} · {report['status']}"
    yield f"Base {report['base']} → head {report['head']}"
    yield (f"{totals['comparable']} comparable · {totals['attempted']} attempted · "
           f"{totals['planned']} planned")
    for record in report["cases"]:
        yield f"- {record['case']['id']} · {record['disposition']} · {record['reason']}"
        if "responses" in record["case"]:
            yield "    Response rules " + json.dumps(record["case"]["responses"])
    for finding in report["findings"]:
        yield f"\n## {finding['case']['id']} · {finding['evidence_id']}\n"
        if "input" in finding["case"]:
            yield "    input " + json.dumps(finding["case"]["input"])
        for side in ("base", "head"):
            yield f"    {side} " + json.dumps(finding[side]["observation"])
    if report["kind"] == "http":
        yield "\nTest export is unsupported for HTTP replay."
    if report["kind"] == "command":
        yield "\nNative test export is unsupported for command replay."


def parser_for(description, *, timeout_help="Per program or preparation step"):
    parser = argparse.ArgumentParser(description=description, allow_abbrev=False)
    parser.register("action", None, Once)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--against", required=True)
    parser.add_argument("--head", help="Candidate ref (default HEAD)")
    parser.add_argument("--config", type=Path, help="Reviewed YAML file (default REPO/undertow.yml)")
    parser.add_argument("--repeats", type=int, help="Batch runs per revision (2–5)")
    parser.add_argument("--max-findings", type=int, help="Stop after this many confirmed findings (1–40)")
    parser.add_argument("--timeout-ms", type=int, help=f"{timeout_help} (1–8000)")
    parser.add_argument("--output", type=Path, required=True, help="New directory for the report and summary")
    return parser


def main():
    parser = parser_for(__doc__)
    return checkout(parser, parser.parse_args(), "command", report_for)


def save_report(report, output):
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    text = "\n".join(summary(report)) + "\n"
    (output / "summary.md").write_text(text, encoding="utf-8")
    return text


def checkout(parser, args, adapter, make_report, *, on_report=None):
    overrides = {key: vars(args)[key] for key in ("repeats", "max_findings", "timeout_ms")
                 if vars(args)[key] is not None}
    try:
        config = load(args.config or args.repo / "undertow.yml", adapter=adapter, **overrides)
        args.output.mkdir(parents=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    try:
        report = make_report(args.repo, args.against, args.head or "HEAD", config)
        text = save_report(report, args.output)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        print(f"{adapter.capitalize()} replay unavailable. {error}", file=sys.stderr)
        return 1
    print(text, end="")
    if on_report and report["status"] != "unavailable":
        try:
            return on_report(report)
        except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
            print(f"Export unavailable. {error}", file=sys.stderr)
            return 1
    return int(report["status"] == "unavailable")


def diagnose(config):
    import os
    import shutil

    path = os.pathsep.join(part for part in os.get_exec_path() if os.path.isabs(part)) or os.defpath
    start = config["command"] if "command" in config else config["http"]["start"]
    for index, argv in enumerate([*config.get("prepare", []), start]):
        if not argv[0].startswith("./") and not shutil.which(argv[0], path=path):
            step = f"prepare step {index + 1}" if argv is not start else "launch"
            raise ValueError(f"Install the configured {step} executable on PATH.")
    print("PATH tools available. Check snapshot files and any preparation outputs during review.")
