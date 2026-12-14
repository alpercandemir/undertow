"""Map adapter scenarios to the existing behavior report without changing its IDs."""

from itertools import groupby

from ..reports import fingerprint


def report_finding(finding):
    scenario = finding["scenario"]
    definition = scenario["definition"]
    result = {"target": scenario["id"], "type": definition["type"]}
    if "probe_sha256" in definition:
        result["probe_sha256"] = definition["probe_sha256"]
    result.update(input=finding["case"]["input"], base=finding["base"]["observation"],
                  head=finding["head"]["observation"])
    if result["type"] == "json":
        result["case"] = finding["case"]["id"]
    if "evidence_id" in finding:
        result["evidence_id"] = finding["evidence_id"]
    return result


def evidence_id(finding):
    return fingerprint(report_finding(finding))


def report_cases(comparisons):
    for scenario, group in groupby(comparisons, key=lambda item: item["scenario"]):
        for index, item in enumerate(group):
            record = {"target": scenario["id"], "index": index}
            if scenario["definition"]["type"] == "json":
                record["case"] = item["case"]["id"]
            record.update(disposition=item["disposition"], reason=item["reason"])
            if "evidence_id" in item:
                record["evidence_id"] = item["evidence_id"]
            yield record


def expectation(report, finding, side):
    """Reconstruct a v1 protocol expectation from either supported report version."""
    digest = fingerprint(finding)
    target = finding["target"]
    definition = {"type": finding["type"], "modules": report.get("probe_modules", []),
                  "probe_sha256": finding["probe_sha256"]}
    # Historical numeric reports have no case index. Use their unique finding ID.
    case_id = finding.get("case")
    if case_id is None:
        case_id = next((f"{target}#{item['index']}" for item in report.get("cases", [])
                        if item.get("evidence_id") == digest), digest)
    return {"side": side, "finding": {
        "evidence_id": digest, "scenario": {"id": target, "definition": definition},
        "case": {"id": case_id, "input": finding["input"]},
        "base": {"revision": report["base"]["sha"], "observation": finding["base"]},
        "head": {"revision": report["head"]["sha"], "observation": finding["head"]},
    }}
