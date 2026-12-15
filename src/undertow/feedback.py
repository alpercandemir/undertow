"""Bounded reviewer-facing projections. Only validated reports enter the publisher."""

import hashlib
import json
import re

from .reports import coverage


def digest(data):
    return hashlib.sha256(data).hexdigest()


def cell(text):
    # Keep Markdown, links, mentions, bidi controls and table delimiters inert.
    text = json.dumps(text, ensure_ascii=True)[1:-1].replace('\\' + '"', '"')
    if len(text) > 160:
        text = "long value omitted · " + digest(text.encode())[:12]
    return "<code>" + "".join(c if c.isalnum() or c == " " else f"&#{ord(c)};" for c in text) + "</code>"


def public(value):
    if isinstance(value, str):
        # Arbitrary text can contain secrets. Expose only short fixture literals.
        if value not in ("", "default", "fallback", "ok", "true", "false", "null", "0", "1"):
            return "hidden string " + digest(value.encode())[:12]
    if isinstance(value, list):
        return list(map(public, value))
    if isinstance(value, dict):
        return {(key if re.fullmatch("[a-zA-Z_]{1,24}", key) else "field " + digest(key.encode())[:12]):
                public(item) for key, item in value.items()}
    return value


def typed(value):
    kind = {bool: "boolean", int: "number", float: "number", str: "string",
            list: "array", dict: "object", type(None): "null"}[type(value)]
    return kind + " " + json.dumps(public(value), allow_nan=False)


def outcome(kind, observation):
    if kind == "command":
        return f"exit {observation['exit']['status']} (output hidden)"
    if kind == "http":
        return "HTTP " + json.dumps([r["status"] for r in observation["returned"]]) + " (body hidden)"
    if "raised" in observation:
        return "raised " + observation["raised"]
    return typed(observation["returned"])


def row(index, report, finding, group):
    kind = report["kind"]
    if kind == "behavior":
        name = finding.get("case", finding["target"])
        value = typed(finding["input"])
        observations = [finding[s] for s in ("base", "head")]
        target = finding["target"]
    else:
        case = finding["case"]
        name, target = case["id"], report["scenario"]["id"]
        if kind == "http":
            value = "request " + case["input_sha256"][:12]
        elif kind == "command":
            value = typed(case["input"])
        else:
            value = "args " + json.dumps(public(case["input"]))
        observations = [finding[s]["observation"] for s in ("base", "head")]
    label = f"{index} - {group.get('target', target)} - {name}"
    if group:
        for item in group["cases"]:
            if item["id"] == name:
                label += " - " + " + ".join(item["sources"])
                break
    results = [outcome(kind, obs) for obs in observations]
    if results[0] == results[1]:
        results = [f"{text} · {digest(json.dumps(obs).encode())[:12]}" for text, obs in zip(results, observations)]
    return "| " + " | ".join(map(cell, (label, value, *results))) + " |"


def selectable(reports):
    """Never turn an interrupted comparison into an adoption request."""
    return all(r.get("cases") and all(
        c["disposition"] not in ("unavailable", "unconfirmed")
        and (c["disposition"] != "not_evaluated" or c["reason"].startswith("per-target finding limit reached"))
        for c in r["cases"]) for r in reports)


def render(reports, plan=None, *, summary=False, references=None):
    plan = plan or {}
    totals = coverage([c for r in reports for c in r.get("cases", [])])
    counts = totals["counts"]
    omitted = sum(t.get("omitted_cases", 0) for t in plan.get("targets", []))
    skipped, excluded = plan.get("skipped", 0), len(plan.get("excluded_files", []))
    partial = bool(skipped or omitted or excluded or totals["planned"] != totals["comparable"])
    findings = sum(len(r["findings"]) for r in reports)
    if not reports:
        title = "Skipped · No eligible targets"
    elif findings:
        title = "Difference observed"
    elif any(r["status"] == "unavailable" for r in reports):
        title = "Comparison unavailable"
    else:
        title = "Partial comparison" if partial else "No difference observed for the compared inputs"
    if not summary and (not reports or (not findings and not partial and title != "Comparison unavailable")):
        return ""
    lines = [f"### Undertow · {title}"]
    if any("cases" not in r for r in reports):
        lines.append("Legacy report · coverage unknown.")
    else:
        lines.append(f"{totals['planned']} planned · {totals['attempted']} attempted · "
                     f"{totals['comparable']} comparable · {counts['unchanged']} unchanged · {findings} confirmed")
        if not totals["attempted"]:
            lines.append("Coverage unknown.")
    if partial:
        lines.append(f"Partial coverage · {skipped} skipped targets · {excluded} excluded files · "
                     f"{omitted} omitted inputs · {counts['not_evaluated']} skipped cases · "
                     f"{counts['unavailable']} unavailable · {counts['unsupported']} unsupported · "
                     f"{counts['unstable']} unstable · {counts['unconfirmed']} unconfirmed")
        if skipped or omitted or excluded or counts["not_evaluated"]:
            lines.append("Check discovery exclusions, time and finding limits in the run.")
        if counts["unsupported"] or counts["unavailable"]:
            lines.append("Check dependencies and return a supported value for each input.")
        if counts["unstable"] or counts["unconfirmed"]:
            lines.append("Check repeatability and whether a case depends on earlier calls.")
    if findings:
        lines.append("A difference may be intentional. Reviewers choose the contract.")
        if plan and not selectable(reports):
            lines.append("Report only. Resolve unfinished comparisons and request a fresh review.")
        if references:
            lines.append("Copy one reference into [Run workflow](" + references[0] + ") on the default branch. "
                         "Leave skip selected for no change. A fresh base (original, which may fail on this PR) "
                         "or head (changed) choice can commit one test to this PR branch.")
        columns = ["Scenario · case", "Input", "Base", "PR head"]
        if references:
            columns.append("Finding reference")
        lines.append("| " + " | ".join(columns) + " |\n|" + " --- |" * len(columns))
        rows = []
        for i, report in enumerate(reports):
            group = plan["groups"][i] if plan else {}
            for finding in report["findings"]:
                entry = row(i + 1, report, finding, group)
                if references:
                    key = references[1].get(finding["evidence_id"])
                    entry += (f" `{key}` |" if key else " Report only |")
                if sum(map(len, rows)) + len(entry) > 40000:
                    break
                rows.append(entry)
        lines[-1] += "\n" + "\n".join(rows)
        if len(rows) < findings:
            lines.append(f"Showing {len(rows)} of {findings}. See the run for all findings.")
    elif reports and title == "Comparison unavailable":
        lines.append("Check the failing scenario, dependencies and repeat results before retrying.")
    return "\n\n".join(lines)
