"""Read-only PR comparison, run from the target checkout."""

from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

from . import budget, evidence, planning, project, workflow
from .preparation import Gap, digest
from .publication import interrupted
from .protocol import ProtocolError
from .reports import coverage
from .feedback import render

ROOT = Path(os.environ["RUNNER_TEMP"])
SETUP = ROOT / "undertow-setup"
OUTPUT = ROOT / "undertow-review"


def append(variable, line):
    with open(os.environ[variable], "a") as stream:
        print(line, file=stream)


def location(index):
    return OUTPUT if not index else OUTPUT / "additional" / str(index)


def environments(plan):
    """Share package trees only between groups of the same adapter."""
    adapters = {}
    for group in plan["groups"]:
        name = group["adapter"]
        adapters.setdefault(name, SETUP if not adapters else SETUP / name)
        yield adapters[name]


def prepare(inputs, plan, jobs):
    with budget.phase(180):
        return prepare_groups(inputs, plan, jobs)


def prepare_groups(inputs, plan, jobs):
    directories = list(environments(plan))
    summaries = []
    for directory in dict.fromkeys(directories or [SETUP]):
        directory.mkdir()
        configs = [job[0] for job, runtime in zip(jobs, directories) if runtime == directory]
        # Check TS last so a shared native environment includes its compiler.
        configs.sort(key=lambda c: c.get("javascript", {}).get("module", "").endswith(".ts"))
        setup = project.prepare(directory, plan["head"], os.getenv("REQUIREMENTS", ""),
                                inputs=inputs, configs=configs or [{}])
        if any(setup[side]["status"] != "ready" for side in ("base", "head")):
            setup["unfinished"] = [{"group": i, "id": c["id"]} for i, group in enumerate(plan["groups"])
                                   for c in group["cases"]]
        ready = project.save(directory, setup)
        summaries.append((directory / "summary.md").read_text())
        if not ready:
            if directory != SETUP:
                for name in ("summary.md", "environment.json"):
                    shutil.copyfile(directory / name, SETUP / name)
            append("GITHUB_STEP_SUMMARY", summaries[-1])
            append("GITHUB_OUTPUT", "setup_failed=true")
            return None
    return "\n".join(summaries)


def checkpoint(plan, receipts):
    """Runner-local progress only. No interrupted directory is an upload."""
    done = len(receipts)
    unfinished = [{"group": i, "id": case["id"]}
                  for i, group in enumerate(plan["groups"]) if i >= done for case in group["cases"]]
    state = {"base": plan["base"], "head": plan["head"], "plan_sha256": identity(plan),
             "completed": done, "receipt_sha256": receipts, "unfinished": unfinished}
    pending = ROOT / "checkpoint.tmp"
    pending.write_text(json.dumps(state))
    pending.replace(ROOT / "checkpoint.json")


def compare(plan, jobs):
    reports, receipts = [], []
    for index, ((config, folder), runtime) in enumerate(zip(jobs, environments(plan), strict=True)):
        os.environ["UNDERTOW_SETUP"] = str(runtime)
        output = location(index)
        output.mkdir(parents=True, exist_ok=True)
        base, head = plan["base"], plan["head"]
        group = plan["groups"][index]
        try:
            budget.remaining(1)
            if "python" in config:
                probe, modules = workflow.probe_for(folder, config)
                report = workflow.python.compare(Path.cwd(), base, head, probe, modules,
                                                 group["max_findings"], repeats=group["repeats"])
            else:
                adapter = {"command": workflow.command, "javascript": workflow.javascript,
                           "http": workflow.http}[group["adapter"]]
                report = adapter.report_at(Path.cwd(), base, head, config)
            if not report["cases"]:
                report = interrupted(group, "adapter unavailable")
        except budget.Expired:
            report = interrupted(group, "invocation deadline reached")
        except (ProtocolError, OSError, tarfile.TarError, subprocess.SubprocessError):
            report = interrupted(group, "adapter unavailable")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        evidence.save(output, config, {}, base, head)
        shutil.copyfile(runtime / "environment.json", output / "environment.json")
        receipts.append(digest((output / "review.json").read_bytes()))
        reports.append(report)
        checkpoint(plan, receipts)
    return reports, receipts


def identity(plan):
    # Preserve all object key order, including nested invocation arguments.
    return digest(json.dumps(plan, separators=(",", ":"), allow_nan=False).encode())


def review(inputs, config, work, clock):
    start = time.monotonic()
    with budget.phase(45):
        plan, jobs = planning.make(inputs, work, config)
        budget.remaining(1)
    seconds = round(time.monotonic() - start, 4)
    checkpoint(plan, [])
    setup_start = time.monotonic()
    environment = prepare(inputs, plan, jobs)
    dependencies = round(time.monotonic() - setup_start, 4)
    if environment is None:
        return 1
    OUTPUT.mkdir()
    shutil.copyfile(SETUP / "environment.json", OUTPUT / "environment.json")
    start = time.monotonic()
    reports, receipts = compare(plan, jobs)
    elapsed = round(time.monotonic() - start, 4)
    totals = coverage([case for report in reports for case in report["cases"]])
    if not reports:
        status = "no_eligible_targets"
    elif any(r["findings"] for r in reports):
        status = "observed_difference"
    elif any(r["status"] == "unavailable" for r in reports):
        status = "unavailable"
    else:
        status = "no_observed_difference"
    partial = bool(plan["skipped"] or plan["excluded_files"] or totals["planned"] != totals["comparable"]
                   or any(t.get("omitted_cases") for t in plan["targets"]))
    results = [{"path": location(i).relative_to(OUTPUT).as_posix(), "status": report["status"],
                "binding_sha256": identity([plan["groups"][i], evidence.configuration_digest(jobs[i][0])]),
                "coverage": report["coverage"], "findings": [f["evidence_id"] for f in report["findings"]]}
               for i, report in enumerate(reports)]
    result = {"version": 1, "results": results, "plan": plan, "plan_sha256": identity(plan), "receipt_sha256": receipts,
              "environment_sha256": digest((OUTPUT / "environment.json").read_bytes()),
              "status": status, "partial": partial, "coverage": totals,
              "review_started_epoch": clock.wall_start,
              "seconds": {"discovery": seconds, "dependencies": dependencies, "comparison": elapsed,
                          "first_comparable": clock.first_comparable, "review": clock.elapsed()}}
    pending = OUTPUT / "plan.tmp"
    pending.write_text(json.dumps(result, indent=2) + "\n")
    pending.replace(OUTPUT / "plan.json")
    title = render(reports, plan, summary=True)
    lines = [title, f"Engine result · `{status}`", f"Changed targets {plan['changed']} · eligible {plan['eligible']} · "
             f"skipped {plan['skipped']} · excluded files {len(plan['excluded_files'])}",
             f"Discovery {seconds} s · comparison {elapsed} s"]
    if partial:
        lines.append("See plan.json for exclusions and case limits.")
        reasons = Counter(item["reason"] for item in plan["targets"] + plan["excluded_files"] if "reason" in item)
        lines.extend(f"- {reason} · {count}" for reason, count in sorted(reasons.items()))
    summary = "\n\n".join([*lines, environment])
    (OUTPUT / "summary.md").write_text(summary)
    append("GITHUB_STEP_SUMMARY", summary.rstrip("\n"))
    append("GITHUB_OUTPUT", "complete=true")
    return int(status == "unavailable" or any(r["kind"] == "incomplete" for r in reports))


def execute(clock):
    os.environ["UNDERTOW_SETUP"] = str(SETUP)
    try:
        budget.remaining(1)
        inputs = project.context(os.environ["HEAD_SHA"])
        try:
            config = project.reviewed(inputs[0])
        except (Gap, ValueError, OSError, SyntaxError, RecursionError):
            append("GITHUB_OUTPUT", "invalid=true")
            append("GITHUB_STEP_SUMMARY", "### Invalid configuration. Check the committed target scenario and probe.")
            return 1
        with tempfile.TemporaryDirectory() as work:
            if sys.argv[1:] != ["review"]:
                return 1
            return review(inputs, config, Path(work), clock)
    except (budget.Expired, Gap, OSError, ValueError, subprocess.SubprocessError, RecursionError, KeyError, TypeError):
        append("GITHUB_STEP_SUMMARY", "### Review unavailable. Check history, tool installation and evidence.")
        return 1


def main():
    with budget.invocation() as clock:
        return execute(clock)


if __name__ == "__main__":
    sys.exit(main())
