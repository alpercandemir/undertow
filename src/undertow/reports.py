"""Behavior report compatibility, selection and presentation."""

import argparse
from collections import Counter
import hashlib
import html
from itertools import groupby
import json

MAX_TARGETS = 6
MAX_FINDINGS = 40


def add_finding_limit(parser):
    def limit(value):
        try:
            number = int(value)
        except ValueError:
            number = 0
        if not 1 <= number <= MAX_FINDINGS:
            raise argparse.ArgumentTypeError(f"expected an integer between 1 and {MAX_FINDINGS}")
        return number

    parser.add_argument("--max-findings", type=limit, default=1,
                        metavar="N", help=f"Confirmed findings per target (1–{MAX_FINDINGS}, default: 1).")


def coverage(records):
    counts = Counter(record["disposition"] for record in records)
    attempted = len(records) - counts["not_evaluated"] - counts["unavailable"]
    comparable = counts["unchanged"] + counts["confirmed_difference"]
    return {"planned": len(records), "attempted": attempted, "comparable": comparable, "counts": counts,
            "percentage": round(100 * comparable / attempted, 1) if attempted else None}


def check_behavior_report(report):
    if not isinstance(report, dict) or report.get("kind") != "behavior":
        raise ValueError("Expected a behavior report.")
    version = report.get("schema_version")
    if type(version) is not int or version not in (1, 2):
        raise ValueError(f"Unsupported behavior report version {version!r}. Expected 1 or 2.")
    findings = report.get("findings", [])
    limit = MAX_TARGETS if version == 1 else MAX_TARGETS * MAX_FINDINGS
    if (not isinstance(findings, list) or len(findings) > limit
            or not findings and report.get("status") == "observed_difference"
            or any(not isinstance(finding, dict) for finding in findings)):
        raise ValueError("Invalid behavior findings.")
    if version == 2:
        for finding in findings:
            if finding.get("evidence_id") != fingerprint(finding):
                raise ValueError("A finding does not match its evidence ID.")
            if finding.get("probe_sha256") != report.get("probe_sha256"):
                raise ValueError("The finding and report identify different probes.")


def input_key_order(value):
    """Visit multi-key objects in input order, including objects inside arrays."""
    if isinstance(value, dict):
        if len(value) > 1:
            yield list(value)
        value = value.values()
    elif not isinstance(value, list):
        return
    for item in value:
        yield from input_key_order(item)


def fingerprint(finding, *, ordered_inputs=()):
    evidence = {key: value for key, value in finding.items() if key != "evidence_id"}
    # Preserve historical hashes when no object in the inputs can be reordered.
    order = [keys for value in ordered_inputs for keys in input_key_order(value)]
    if order:
        evidence["input_key_order"] = order
    return hashlib.sha256(json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def invocation_id(finding):
    return fingerprint(finding, ordered_inputs=[finding["case"]["input"]])


class FindingID(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "supply only one evidence ID")
        setattr(namespace, self.dest, values)


def select_finding(findings, evidence_id, *, identify=fingerprint):
    if evidence_id is not None:
        findings = [finding for finding in findings if identify(finding) == evidence_id]
        if not findings:
            raise ValueError("Unknown evidence ID. Use the full --finding ID from this comparison.")
        if len(findings) > 1:
            raise ValueError("The evidence ID is ambiguous. Multiple findings have the same ID.")
    if len(findings) != 1:
        raise ValueError("Select exactly one finding with --finding.")
    return findings[0]


def coverage_lines(report):
    totals = report["coverage"]
    planned, attempted, comparable = totals["planned"], totals["attempted"], totals["comparable"]
    if attempted:
        label = "Complete coverage" if comparable == planned else "Partial coverage"
        yield (f"{label} · {comparable} of {attempted} attempted cases comparable "
               f"({totals['percentage']:g}%) · {planned} planned")
    else:
        yield f"Coverage unavailable · 0 attempted cases · {planned} planned"
    if totals["counts"]:
        labels = []
        for name, count in totals["counts"].items():
            label = "confirmed differences" if name == "confirmed_difference" and count > 1 else name.replace("_", " ")
            labels.append(f"{count} {label}")
        yield " · ".join(labels)

    def group_key(record):
        return record["target"], record.get("case"), record["disposition"], record["reason"]

    for (target, name, disposition, reason), group in groupby(report["cases"], group_key):
        indexes = [record["index"] for record in group]
        identity = name or f"#{indexes[0]}"
        if len(indexes) > 1:
            identity += f"–#{indexes[-1]}"
        yield f"{target} · {identity} · {disposition.replace('_', ' ')} · {reason}"


def status_message(status):
    return {
        "observed_difference": "Behavior difference observed.",
        "no_observed_difference": "No difference observed for the compared inputs.",
        "unavailable": "Comparison unavailable.",
    }[status]


def summary(report, invocation):
    lines = ["## Undertow behavior replay", "", f"**{status_message(report['status'])}**", "",
             f"Base `{report['base']['sha'][:7]}` · PR head `{report['head']['sha'][:7]}`", ""]
    lines.extend(f"- {html.escape(line)}" for line in coverage_lines(report))
    lines.append("")
    for finding in report["findings"]:
        if "case" in finding:
            lines.append(f"Case · <code>{html.escape(finding['case'])}</code>")
        lines.extend([f"<code>{html.escape(invocation(finding))}</code>",
                      f"- Base · <code>{html.escape(json.dumps(finding['base']))}</code>",
                      f"- PR head · <code>{html.escape(json.dumps(finding['head']))}</code>",
                      f"- Evidence ID · `{finding['evidence_id']}`", ""])
    lines.extend(f"- {html.escape(note)}" for note in report["notes"])
    return "\n".join(lines) + "\n"


def choose_finding(findings):
    choices = {str(number): finding["evidence_id"] for number, finding in enumerate(findings, 1)}
    while True:
        try:
            answer = input(f"Choose a finding [1–{len(findings)}, evidence ID, or skip] ").strip()
        except EOFError:
            return None
        if answer.lower() in {"", "skip"}:
            return None
        if answer in choices or answer in choices.values():
            return choices.get(answer, answer)


def choose_expectation(choice):
    if choice != "ask":
        return choice
    while True:
        try:
            selected = input("Keep base, head, or skip the export? [base/head/skip] ").strip().lower()
        except EOFError:
            return None
        if selected in {"base", "head"}:
            return selected
        if selected in {"", "skip"}:
            return None


class Once(argparse.Action):
    def __call__(self, parser, namespace, value, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "supply this option only once")
        setattr(namespace, self.dest, value)
