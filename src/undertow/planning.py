"""Ordered Actions plans. Only reviewed inputs and public projections leave the runner."""

import json
import platform
from pathlib import Path

from . import project
from .preparation import Gap, digest
from .javascript import automatic as native
from .python import automatic as python
from .python.discovery import discover
from .http.cli import public_case
from .reports import MAX_TARGETS, fingerprint
from .command.config import plan as configured_plan

MAX_FILES = 12
MAX_CASES = 12


def changes(left, right):
    return sorted(p for p in left.files.keys() | right.files.keys()
                  if left.files.get(p) != right.files.get(p) and p.suffix in native.SUFFIXES | {".py"})


def inspect(inputs):
    target, left, right = inputs
    paths = changes(left, right)
    selected = project.selected_root(target, {})
    excluded, targets, pairs = [], [], []
    for index, path in enumerate(paths):
        reason = None
        if index >= MAX_FILES:
            reason = "file limit"
        elif any(path not in t.files for t in (left, right)):
            reason = "source missing on one side"
        elif any(not t.files[path][0].startswith(b"100") for t in (left, right)):
            reason = "irregular source"
        elif any(int(t.files[path][2]) > 128 * 1024 for t in (left, right)):
            reason = "source size limit"
        else:
            try:
                sources = [tree.read(path) for tree in (left, right)]
                if path.suffix in native.SUFFIXES:
                    reason = native.exclusion(path, (left, right))
                    if not reason:
                        pairs.append([str(path), *(s.decode() for s in sources)])
                        continue
                else:
                    targets.extend(python.inspect_pair(path, sources, (left, right), selected))
            except (Gap, SyntaxError, ValueError, RecursionError):
                reason = "invalid source or layout"
        if reason:
            excluded.append({"path": str(path), "reason": reason})
    parser = {"python": platform.python_version()}
    if pairs:
        found, notes, versions = native.inspect_pairs(pairs)
        parser.update(versions)
        targets.extend(found)
        excluded.extend(notes)
    return targets, excluded, parser


def group(config, folder, source, target):
    adapter = next(key for key in ("python", "javascript", "command", "http") if key in config)
    info = {"target": target, "adapter": adapter, "name": config["name"],
            "repeats": config.get("repeats", 2),
            "max_findings": config.get("max_findings", 1 if adapter == "python" else 40)}
    if adapter == "python":
        value = config["python"]
        flow, = discover(folder / value["probe"], value["modules"], None, None)
        info["definition"] = flow["scenario"]["definition"]
        call = python.forwarded_call(folder / value["probe"], value["modules"])
        if call:
            info["call"] = call
        cases = flow["cases"]
    else:
        info["timeout_ms"] = config.get("timeout_ms", 2000)
        if adapter == "javascript":
            info["definition"] = config["javascript"]
        cases = [{"id": key, "input": value} for key, value in config["cases"].items()]
        if adapter in ("http", "command"):
            info["definition_sha256"] = fingerprint(configured_plan(config)["scenario"]["definition"])
        if adapter == "http":
            info["startup_ms"] = config["http"].get("startup_ms", 2000)
            cases = [public_case(case) for case in cases]
        if adapter == "command":
            info["compare"] = config.get("compare", {})
    info["cases"] = [dict(case, sources=[source]) for case in cases]
    return info


def supplement(item, values, configured):
    """A display name never identifies an invocation. Keep object order and scalar types."""
    cases = {}
    for index, value in enumerate(values, 1):
        key = f"auto_{index}"
        existing = next((case for case in configured if json.dumps(case["input"]) == json.dumps(value)), None)
        if existing is None:
            cases[key] = value
        else:
            existing["sources"].append("automatic")
            existing["automatic"] = {"target": item["target"], "id": key}
    return cases


def make(inputs, work, config):
    target, left, right = inputs
    targets, excluded, parser = inspect(inputs)
    plan = {"parser": parser, "target": target.revision, "base": left.revision, "head": right.revision,
            "limits": {"files": MAX_FILES, "targets": MAX_TARGETS, "cases_per_target": MAX_CASES,
                       "batch_seconds": 8, "replay_seconds_per_group": 45},
            "targets": [], "excluded_files": excluded, "groups": []}
    jobs = []
    invocation = None
    if config:
        plan["configuration_sha256"] = digest(target.read(Path("undertow.yml")))
        plan["groups"].append(group(config, Path.cwd(), "configured", config["name"]))
        jobs.append((config, Path.cwd()))
        if "python" in config:
            value = config["python"]
            invocation = python.forwarded_call(Path(value["probe"]), value["modules"])
        elif "javascript" in config and config.get("timeout_ms", 2000) == 2000:
            invocation = config["javascript"]
    eligible = 0
    for item in sorted(targets, key=lambda i: i["target"]):
        entry = {"target": item["target"]}
        plan["targets"].append(entry)
        if "reason" in item or eligible >= MAX_TARGETS:
            entry["reason"] = item.get("reason", "target limit")
            continue
        eligible += 1
        values = item["inputs"]
        entry["omitted_cases"] = max(0, len(values) - MAX_CASES)
        overlap = []
        if invocation == item["call"]:
            overlap = plan["groups"][0]["cases"]
        cases = supplement(item, values[:MAX_CASES], overlap)
        if not cases:
            continue
        folder = work.resolve() / str(eligible)
        folder.mkdir(parents=True)
        auto = (python.forwarding(item["call"], cases, folder) if item["adapter"] == "python"
                else native.configuration(item["call"], cases))
        jobs.append((auto, folder))
        plan["groups"].append(group(auto, folder, "automatic", entry["target"]))
    plan.update(changed=len(targets), eligible=eligible, skipped=len(targets) - eligible)
    return plan, jobs
