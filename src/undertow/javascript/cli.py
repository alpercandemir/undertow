"""Replay a named JavaScript or TypeScript function."""

import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time

import yaml

from undertow.command.cli import checkout, parser_for
from undertow.command.config import plan
from undertow.coordinator import isolated_call, replay, verify_and_save
from undertow.git import revisions, snapshots
from undertow.protocol import Adapter
from undertow.reports import coverage, invocation_id, select_finding
from undertow.javascript.export import TEST

WORKER = [sys.executable, "-IB", Path(__file__).with_name("worker.py")]


def report_for(repo, against, head_ref, config):
    return report_at(repo, *revisions(repo, against, head_ref), config)


def report_at(repo, base, head, config):
    adapter = Adapter(WORKER)
    workflow = plan(config)
    limit, repeats = config.get("max_findings", 40), config.get("repeats", 2)
    with snapshots(repo, base, head) as trees:
        result = replay(adapter, trees, [workflow], limit=limit, repeats=repeats)
    return {"kind": "javascript", "schema_version": 1, "status": result.status,
            "base": base, "head": head, "scenario": workflow["scenario"],
            "repeats": repeats, "max_findings": limit, "timeout_ms": config.get("timeout_ms", 2000),
            "coverage": coverage(result.comparisons), "notes": result.notes,
            "cases": result.comparisons, "findings": result.findings}


def discover(trees):
    with tempfile.TemporaryDirectory() as directory:
        diagnostics = Path(directory) / "notes.json"
        adapter = Adapter([*WORKER, "--base-tree", trees["base"].path, "--diagnostics", diagnostics])
        result = isolated_call(adapter, "discover", trees["head"], time.monotonic() + 8)
        return result["suggestions"], json.loads(diagnostics.read_bytes())


def configuration(suggestion):
    scenario = suggestion["scenario"]
    return {**scenario["definition"], "name": scenario["id"],
            "cases": {item["id"]: item["input"] for item in suggestion["cases"]}}


def suggest(args):
    base, head = revisions(args.repo, args.against, args.head or "HEAD")
    with snapshots(args.repo, base, head) as trees:
        suggestions, notes = discover(trees)
    notes.append("Only changed named ESM functions with zero or one simple parameter. Review and edit inputs.")
    files = []
    for index, suggestion in enumerate(suggestions, 1):
        config = configuration(suggestion)
        name = f"{index:02}-{config['name']}.yml"
        (args.output / name).write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        files.append(name)
    record = {"base": base, "head": head, "suggestions": files, "notes": notes}
    (args.output / "discovery.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(*files, *notes, sep="\n")
    return int(not files)


def export(args, report):
    finding = select_finding(report["findings"], args.finding, identify=invocation_id)
    choice = {"side": args.expect, "finding": finding}
    adapter = Adapter(WORKER)
    draft = adapter.call("generate", expectation=choice)["draft"]
    if args.draft_only:
        destination = args.output / "draft.test.mjs"
        with destination.open("xb") as stream:
            stream.write(draft["source"].encode("utf-8"))
        print(f"Unverified draft saved to {destination}")
        return 0
    with snapshots(args.repo, report["base"], report["head"]) as trees:
        record = verify_and_save(adapter, trees, choice, draft, args.output / TEST, include_proofs=True)
    for side, reason in record["diagnostics"].items():
        print(f"{side}: {reason}", file=sys.stderr)
    if record["verified"]:
        print(f"Verified {args.expect} behavior in {args.output / TEST}")
        return 0
    print("Verification failed. No test saved.", file=sys.stderr)
    return 1


def main():
    parser = parser_for(__doc__, timeout_help="Per invocation or test run")
    parser.add_argument("--discover", action="store_true", help="Write editable suggestions without replay")
    parser.add_argument("--expect", choices=("base", "head"), help="Verify this side of a confirmed finding")
    parser.add_argument("--runner", choices=("node:test",), help="Supported export runner (default node:test)")
    parser.add_argument("--finding", help="Full evidence ID (required for multiple findings)")
    parser.add_argument("--draft-only", action="store_true", help="Save a draft without running verification")
    args = parser.parse_args()
    if args.discover and args.expect:
        parser.error("discovery does not accept an expectation")
    if not args.expect and (args.draft_only or args.finding is not None or args.runner):
        parser.error("--draft-only, --runner and --finding require --expect")
    if not args.discover:
        return checkout(parser, args, "javascript", report_for,
                        on_report=(lambda report: export(args, report)) if args.expect else None)
    if any(value is not None for value in (args.config, args.timeout_ms, args.repeats, args.max_findings)):
        parser.error("discovery does not accept replay settings")
    try:
        args.output.mkdir(parents=True)
        return suggest(args)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        print(f"Discovery unavailable. {error}", file=sys.stderr)
        return 1


def diagnose(*, needs_compiler):
    from .runtime import check_node
    from ..command.process import Unavailable

    root = Path(__file__).parent
    required = ("package.json", "package-lock.json", "build.mjs", "invoke.mjs", "values.mjs",
                "reporter.mjs", "discover.mjs")
    if any(not (root / name).is_file() for name in required):
        raise ValueError("Missing JavaScript adapter assets. Reinstall the Undertow wheel.")
    try:
        check_node(time.monotonic() + 3)
    except Unavailable:
        raise ValueError("Install Node.js 24 or 26 on PATH.") from None
    compiler = root / "node_modules/typescript"
    try:
        installed = json.loads((compiler / "package.json").read_bytes())["version"]
    except (OSError, ValueError, KeyError, TypeError):
        installed = None
    if installed != "5.9.3" or not (compiler / "lib/typescript.js").is_file():
        fix = ("Install TypeScript 5.9.3 in the adapter. Run npm ci --ignore-scripts --no-audit "
               "from the installed undertow/javascript directory. See docs/installation.md.")
        if needs_compiler:
            raise ValueError(fix)
        print("Optional for explicit JavaScript. Discovery requires the compiler.", fix)
    else:
        print("TypeScript 5.9.3 installed.")
    print("Node.js runtime supported. Export uses node:test.")
