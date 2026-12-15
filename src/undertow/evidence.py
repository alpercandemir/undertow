"""Bind installed reviews to their ordered settings without publishing private values."""

import hashlib
import json
import os
from pathlib import Path

from .protocol import unique_object
from .reports import fingerprint, invocation_id


def configuration_digest(config):
    cases = config.get("cases", {})
    settings = {"config": config, "order": list(cases)}
    inputs = ()
    if "javascript" in config:
        inputs = cases.values()
    elif "http" in config:
        from .http.cli import payloads
        inputs = (body for steps in cases.values() for body in payloads(steps))
    return fingerprint(settings, ordered_inputs=inputs)


def receipt(config, overrides, data, base, head):
    record = {"version": 1, "base": base, "head": head, "overrides": overrides,
              "configuration_sha256": configuration_digest(config),
              "report_sha256": hashlib.sha256(data).hexdigest()}
    if setup := os.getenv("UNDERTOW_SETUP"):
        from .preparation import runtime_digest
        raw = (Path(setup) / "environment.json").read_bytes()
        environment = json.loads(raw)
        for side, revision in (("base", base), ("head", head)):
            entry = environment[side]
            if (entry["revision"] != revision or entry["status"] != "ready"
                    or entry["runtime_sha256"] != runtime_digest(Path(setup) / revision)):
                raise ValueError("Prepared environment changed. Repeat the comparison.")
        record["environment_sha256"] = hashlib.sha256(raw).hexdigest()
    return record


def save(directory, config, overrides, base, head):
    data = (directory / "report.json").read_bytes()
    record = receipt(config, overrides, data, base, head)
    with (directory / "review.json").open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def read(directory):
    try:
        record = json.loads((directory / "review.json").read_bytes(), object_pairs_hook=unique_object)
        if type(record["version"]) is not int or record["version"] != 1:
            raise ValueError
        if "environment_sha256" in record:
            raw = (directory / "environment.json").read_bytes()
            if hashlib.sha256(raw).hexdigest() != record["environment_sha256"]:
                raise ValueError
        overrides = record["overrides"]
        if not isinstance(overrides, dict) or set(overrides) - {"timeout_ms", "max_findings", "repeats"}:
            raise ValueError
        if any(type(number) is not int for number in overrides.values()):
            raise ValueError
        data = (directory / "report.json").read_bytes()
        report = json.loads(data, object_pairs_hook=unique_object)
        if not isinstance(report, dict) or hashlib.sha256(data).hexdigest() != record["report_sha256"]:
            raise ValueError
        return record, data, report
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        raise ValueError("Missing, edited or invalid evidence. Use an intact review directory.") from None


def validate(report, workflow, base, head):
    """Check the links from confirmed records back to reviewed v1 inputs."""
    from .python.evidence import expectation
    from .reports import check_behavior_report

    try:
        scenario = workflow["scenario"]
        definition = scenario["definition"]
        probe = "probe_sha256" in definition

        def case_digest(case):
            return fingerprint(case, ordered_inputs=() if probe else [case["input"]])

        if probe:
            check_behavior_report(report)
            if (report["schema_version"] != 2 or report["probe_modules"] != definition["modules"]
                    or report["probe_sha256"] != definition["probe_sha256"]
                    or (report["base"]["sha"], report["head"]["sha"]) != (base, head)):
                raise ValueError
        elif (report["kind"] != "javascript" or type(report["schema_version"]) is not int
              or report["schema_version"] != 1 or fingerprint(report["scenario"]) != fingerprint(scenario)
              or (report["base"], report["head"]) != (base, head)):
            raise ValueError
        if report["status"] != "observed_difference" or not report["findings"]:
            raise ValueError
        links = []
        for case, record in zip(workflow["cases"], report["cases"], strict=True):
            if not probe and (case_digest(record["case"]) != case_digest(case)
                              or fingerprint(record["scenario"]) != fingerprint(scenario)
                              or (record["base"], record["head"]) != (base, head)):
                raise ValueError
            if record["disposition"] == "confirmed_difference":
                links.append((case, record["evidence_id"]))
        identify = fingerprint if probe else invocation_id
        for item, (case, link) in zip(report["findings"], links, strict=True):
            saved = expectation(report, item, "base")["finding"] if probe else item
            if (link != item["evidence_id"] or link != identify(item)
                    or (saved["base"]["revision"], saved["head"]["revision"]) != (base, head)
                    or fingerprint(saved["scenario"]) != fingerprint(scenario)
                    or case_digest(saved["case"]) != case_digest(case)):
                raise ValueError
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise ValueError("Expected a confirmed finding with unchanged inputs. Repeat review before export.") from None
