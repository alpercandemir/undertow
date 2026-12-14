"""Replay local HTTP requests from a reviewed scenario."""

from pathlib import Path
import signal
import sys

from undertow.command.cli import checkout, parser_for
from undertow.command.config import plan
from undertow.coordinator import replay
from undertow.git import revisions, snapshots
from undertow.protocol import Adapter
from undertow.reports import coverage, fingerprint


def report_for(repo, against, head_ref, config):
    return report_at(repo, *revisions(repo, against, head_ref), config)


def payloads(steps):
    return (step["json"] for step in steps if "json" in step)


def report_at(repo, base, head, config):
    adapter = Adapter([sys.executable, "-IB", Path(__file__).with_name("worker.py")])
    workflow = plan(config)
    limit, repeats = config.get("max_findings", 40), config.get("repeats", 2)
    identity = {"id": config["name"], "definition_sha256": fingerprint(workflow["scenario"]["definition"])}

    def public(record):
        case = record["case"]
        steps = case["input"]
        projected = {"id": case["id"], "input_sha256": fingerprint({"steps": steps}, ordered_inputs=payloads(steps)),
                     "responses": [step.get("response", {}) for step in steps]}
        return dict(record, scenario=identity, case=projected)

    with snapshots(repo, base, head) as trees:
        result = replay(adapter, trees, [workflow], limit=limit, repeats=repeats,
                        evidence_id=lambda finding: fingerprint(public(finding)))
    return {"kind": "http", "schema_version": 1, "status": result.status, "base": base, "head": head,
            "scenario": identity, "repeats": repeats, "max_findings": limit,
            "timeout_ms": config.get("timeout_ms", 2000), "startup_ms": config["http"].get("startup_ms", 2000),
            "coverage": coverage(result.comparisons), "notes": result.notes,
            "cases": list(map(public, result.comparisons)), "findings": list(map(public, result.findings))}


def main():
    parser = parser_for(__doc__, timeout_help="Per HTTP request or preparation step")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        return checkout(parser, parser.parse_args(), "http", report_for)
    except KeyboardInterrupt:
        print("HTTP replay interrupted.", file=sys.stderr)
        return 130
