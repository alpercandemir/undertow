"""Read-only PR comparison and existing eager verification, run from the target checkout."""

from collections import Counter
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from . import evidence, planning, project, workflow
from .preparation import Gap, digest
from .reports import coverage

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
    directories = list(environments(plan))
    summaries = []
    for directory in dict.fromkeys(directories or [SETUP]):
        directory.mkdir()
        configs = [job[0] for job, runtime in zip(jobs, directories) if runtime == directory]
        # Check TS last so a shared native environment includes its compiler.
        configs.sort(key=lambda c: c.get("javascript", {}).get("module", "").endswith(".ts"))
        setup = project.prepare(directory, plan["head"], os.getenv("REQUIREMENTS", ""),
                                inputs=inputs, configs=configs or [{}])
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


def compare(plan, jobs):
    reports, summaries, receipts = [], [], []
    for index, ((config, folder), runtime) in enumerate(zip(jobs, environments(plan), strict=True)):
        os.environ["UNDERTOW_SETUP"] = str(runtime)
        output = location(index)
        output.mkdir(parents=True, exist_ok=True)
        base, head = plan["base"], plan["head"]
        if "python" in config:
            probe, modules = workflow.probe_for(folder, config)
            report = workflow.python.compare(Path.cwd(), base, head, probe, modules,
                                             config.get("max_findings", 1), repeats=config.get("repeats", 2))
            text = workflow.python.write_report(report, output)
        else:
            adapter = {"command": workflow.command, "javascript": workflow.javascript,
                       "http": workflow.http}[plan["groups"][index]["adapter"]]
            report = adapter.report_at(Path.cwd(), base, head, config)
            text = workflow.command.save_report(report, output)
        evidence.save(output, config, {}, base, head)
        shutil.copyfile(runtime / "environment.json", output / "environment.json")
        receipts.append(digest((output / "review.json").read_bytes()))
        reports.append(report)
        target = plan["groups"][index]["target"]
        summaries.append(f"### Scenario {index + 1} · <code>{html.escape(target)}</code>\n\n{text}")
    return reports, summaries, receipts


def identity(plan):
    # Preserve all object key order, including nested invocation arguments.
    return digest(json.dumps(plan, separators=(",", ":"), allow_nan=False).encode())


def review(inputs, config, work):
    start = time.monotonic()
    plan, jobs = planning.make(inputs, work, config)
    seconds = round(time.monotonic() - start, 4)
    environment = prepare(inputs, plan, jobs)
    if environment is None:
        return 1
    OUTPUT.mkdir()
    shutil.copyfile(SETUP / "environment.json", OUTPUT / "environment.json")
    start = time.monotonic()
    reports, summaries, receipts = compare(plan, jobs)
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
                "coverage": report["coverage"], "findings": [f["evidence_id"] for f in report["findings"]]}
               for i, report in enumerate(reports)]
    result = {"version": 1, "results": results, "plan": plan, "plan_sha256": identity(plan), "receipt_sha256": receipts,
              "environment_sha256": digest((OUTPUT / "environment.json").read_bytes()),
              "status": status, "partial": partial, "coverage": totals,
              "seconds": {"discovery": seconds, "comparison": elapsed}}
    (OUTPUT / "plan.json").write_text(json.dumps(result, indent=2) + "\n")
    title = "No eligible targets" if not reports else status.replace("_", " ").capitalize()
    counts = totals["counts"]
    lines = [f"## {title}", f"Changed targets {plan['changed']} · eligible {plan['eligible']} · "
             f"skipped {plan['skipped']} · excluded files {len(plan['excluded_files'])}",
             f"Planned {totals['planned']} · attempted {totals['attempted']} · comparable {totals['comparable']}",
             f"Confirmed {counts['confirmed_difference']} · unchanged {counts['unchanged']} · "
             f"Unconfirmed {counts['unconfirmed']} · unavailable {counts['unavailable']}",
             f"Discovery {seconds} s · comparison {elapsed} s"]
    if partial:
        lines.append("Partial coverage. See plan.json for exclusions and case limits.")
        reasons = Counter(item["reason"] for item in plan["targets"] + plan["excluded_files"] if "reason" in item)
        lines.extend(f"- {reason} · {count}" for reason, count in sorted(reasons.items()))
    if counts["confirmed_difference"]:
        lines.append("A reproducible difference may be intentional.")
    summary = "\n\n".join([*lines, *summaries, environment])
    (OUTPUT / "summary.md").write_text(summary)
    append("GITHUB_STEP_SUMMARY", summary.rstrip("\n"))
    append("GITHUB_OUTPUT", "complete=true")
    return int(status == "unavailable")


def verify(inputs, config, work):
    result = json.loads((OUTPUT / "plan.json").read_bytes())
    plan, jobs = planning.make(inputs, work, config)
    if (result["version"] != 1 or identity(plan) != result["plan_sha256"]
            or identity(result["plan"]) != identity(plan) or len(jobs) != len(result["receipt_sha256"])):
        raise Gap("Changed plan")
    saved = False
    number = 0
    for index, ((settings, folder), runtime) in enumerate(zip(jobs, environments(plan), strict=True)):
        os.environ["UNDERTOW_SETUP"] = str(runtime)
        directory = location(index)
        if digest((directory / "review.json").read_bytes()) != result["receipt_sha256"][index]:
            raise Gap("Changed receipt")
        _, _, report = evidence.read(directory)
        if report["kind"] not in ("behavior", "javascript"):
            continue
        for finding in report["findings"]:
            number += 1
            if number == 1:
                append("GITHUB_STEP_SUMMARY", "### Choose a regression test\nKeep at most one option per finding."
                       "\n\n| Finding | Base | Head |\n| --- | --- | --- |")
            options = []
            for side in ("base", "head"):
                relative = f"{number}/{side}"
                output = ROOT / "undertow-exports" / relative
                args = SimpleNamespace(repo=Path.cwd(), against="HEAD", head=plan["head"], evidence=directory,
                                       finding=finding["evidence_id"], expect=side, output=output, draft_only=False)
                try:
                    verified = workflow.export(args, prepared=settings, probe_root=folder) == 0
                except (ValueError, OSError, subprocess.SubprocessError):
                    verified = False
                if verified:
                    destination = ROOT / "undertow-tests" / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    output.rename(destination)
                    saved = True
                    options.append(f"Verified · `{relative}`")
                else:
                    options.append("Unavailable")
            append("GITHUB_STEP_SUMMARY", f"| {number} · `{finding['evidence_id'][:12]}` | {options[0]} | {options[1]} |")
    if saved:
        append("GITHUB_OUTPUT", "tests=true")
    return 0


def main():
    os.environ["UNDERTOW_SETUP"] = str(SETUP)
    try:
        inputs = project.context(os.environ["HEAD_SHA"])
        try:
            config = project.reviewed(inputs[0])
        except (Gap, ValueError, OSError, SyntaxError, RecursionError):
            append("GITHUB_STEP_SUMMARY", "### Invalid configuration. Check the committed target scenario and probe.")
            return 1
        with tempfile.TemporaryDirectory() as work:
            if sys.argv[1:] == ["verify"]:
                return verify(inputs, config, Path(work))
            return review(inputs, config, Path(work))
    except (Gap, OSError, ValueError, subprocess.SubprocessError, RecursionError, KeyError, TypeError):
        append("GITHUB_STEP_SUMMARY", "### Review unavailable. Check history, tool installation and evidence.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
