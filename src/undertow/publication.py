"""Read a single authenticated Actions archive as data, without extraction."""

import io
import json
import re
import stat
import zipfile

from .feedback import digest, render
from .reports import check_behavior_report, coverage, fingerprint, invocation_id

LIMIT = 8 * 1024 * 1024
DISPOSITIONS = {"unchanged", "confirmed_difference", "unconfirmed", "unavailable",
                "unsupported", "not_evaluated", "unstable"}


def require(condition):
    if not condition:
        raise ValueError("Invalid review evidence")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def encode(value, *, sort=False):
    return json.dumps(value, sort_keys=sort, separators=(",", ":"), allow_nan=False).encode()


def decode(data):
    result = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    encode(result)  # Reject nonfinite numbers including overflowing exponents.
    return result


def same(left, right):
    require(encode(left) == encode(right))  # Neither coerce booleans nor reorder inputs.


def integer(value, low=0, high=100000):
    require(type(value) is int and low <= value <= high)
    return value


def hash_value(value):
    require(re.fullmatch("[0-9a-f]{64}", value))
    return value


def read_archive(data, *, proposal=False):
    require(len(data) <= LIMIT)
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(len(archive.filelist) <= 24 and sum(i.file_size for i in archive.filelist) <= LIMIT)
        for item in archive.filelist:
            name = item.filename
            require(name == item.orig_filename and name not in files and item.file_size <= LIMIT // 2
                    and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                    and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            files[name] = archive.read(item)
    if proposal:
        require(set(files) == {"test.txt", "proof.json"})
        return files
    require(files.pop("summary.md"))  # Never interpret the supplied Markdown.
    return files


def check_environment(raw, target, base, head, engine, *, setup=False):
    env = decode(raw)
    integer(env["version"], 1, 1)
    require(env["target"] == target and env["engine"] == engine)
    failed = []
    for side, revision in (("base", base), ("head", head)):
        item = env[side]
        require(item["revision"] == revision and isinstance(item["packages"], list))
        if item["status"] == "ready":
            hash_value(item["runtime_sha256"])
        else:
            require(setup and item["status"] in ("skipped", "unavailable"))
            if item["status"] == "unavailable":
                require(isinstance(item["reason"], str))
                failed.append(side)
    require(bool(failed) == setup)
    return failed


def check_observation(kind, value):
    require(isinstance(value, dict) and len(value) == 1)
    if kind == "command":
        integer(value["exit"]["status"], -2147483648, 2147483647)
    elif kind == "http":
        require(isinstance(value["returned"], list) and value["returned"])
        for step in value["returned"]:
            integer(step["status"], 200, 599)
    else:
        require("returned" in value or isinstance(value.get("raised"), str))


def interrupted(group, reason):
    """Describe only the ordered work left without a usable adapter report."""
    require(reason in ("invocation deadline reached", "adapter unavailable"))
    disposition = "not_evaluated" if reason == "invocation deadline reached" else "unavailable"
    cases = [{"id": case["id"], "disposition": disposition, "reason": reason} for case in group["cases"]]
    return {"kind": "incomplete", "status": "unavailable", "notes": [reason], "cases": cases,
            "coverage": coverage(cases), "findings": []}


def check_report(report, group, base, head):
    if report["kind"] == "incomplete":
        same(report, interrupted(group, report["notes"][0]))
        return
    kind = report["kind"]
    require(kind == {"python": "behavior", "javascript": "javascript",
                     "command": "command", "http": "http"}[group["adapter"]])
    require(isinstance(report["findings"], list) and isinstance(report["notes"], list))
    limit = integer(group["max_findings"], 1, 40)
    integer(group["repeats"], 2, 5)
    same(report["max_findings"], limit)
    require(len(report["findings"]) <= limit)
    if kind == "behavior":
        check_behavior_report(report)
        require(report["schema_version"] == 2)
        definition = group["definition"]
        same(report["probe_modules"], definition["modules"])
        if report["cases"]:
            require(hash_value(report["probe_sha256"]) == definition["probe_sha256"])
        require((report["base"]["sha"], report["head"]["sha"]) == (base, head))
    else:
        integer(report["schema_version"], 1, 1)
        require((report["base"], report["head"]) == (base, head))
        for key in ("timeout_ms", "repeats", "startup_ms", "compare"):
            same(report.get(key), group.get(key))
        scenario = report["scenario"]
        require(scenario["id"] == group["name"])
        if kind == "javascript":
            definition = scenario["definition"]
            require(definition["version"] == 1 and definition["javascript"] == group["definition"]
                    and definition.get("timeout_ms", 2000) == group["timeout_ms"])
        else:
            require(hash_value(scenario["definition_sha256"]) == group["definition_sha256"])
    cases = report["cases"]
    require(isinstance(cases, list) and isinstance(group["cases"], list) and 1 <= len(group["cases"]) <= 40)
    # A Python discovery failure can precede the first batch.
    if not cases:
        require(kind == "behavior" and report["status"] == "unavailable" and not report["findings"])
    findings = iter(report["findings"])
    for i, record in enumerate(cases):
        planned = group["cases"][i]
        case = {k: v for k, v in planned.items() if k not in ("sources", "automatic")}
        disposition = record["disposition"]
        require(disposition in DISPOSITIONS and isinstance(record["reason"], str))
        if kind == "behavior":
            require(integer(record["index"]) == i)
            require(record.get("case", f"{record['target']}#{i}") == case["id"])
        else:
            same(record["case"], case)
            same(record["scenario"], scenario)
            require((record["base"], record["head"]) == (base, head))
        if disposition != "confirmed_difference":
            require("evidence_id" not in record)
            continue
        require(base != head and record["reason"] == "difference reproduced with the input alone")
        finding = next(findings, None)
        require(finding and finding["evidence_id"] == record["evidence_id"])
        identify = invocation_id if kind == "javascript" else fingerprint
        require(identify(finding) == finding["evidence_id"])
        if kind == "behavior":
            require(finding["target"] == record["target"] and finding.get("case") == record.get("case")
                    and finding["type"] == definition["type"])
            same(finding["input"], case["input"])
            left, right = finding["base"], finding["head"]
        else:
            same(finding["case"], case)
            same(finding["scenario"], scenario)
            require((finding["base"]["revision"], finding["head"]["revision"]) == (base, head))
            left, right = (finding[s]["observation"] for s in ("base", "head"))
        check_observation(kind, left)
        check_observation(kind, right)
        require(encode(left, sort=True) != encode(right, sort=True))
    require(not list(findings) and (not cases or len(cases) == len(group["cases"])))
    same(report["coverage"], coverage(cases))
    status = ("observed_difference" if report["findings"] else
              "unavailable" if report["notes"] or not cases else "no_observed_difference")
    require(report["status"] == status)
    if status == "no_observed_difference":
        require(report["coverage"]["comparable"] > 0
                and all(c["disposition"] in ("unchanged", "unstable", "unsupported") for c in cases))


def check_plan(plan):
    require(plan["limits"] == {"files": 12, "targets": 6, "cases_per_target": 12,
                               "batch_seconds": 8, "replay_seconds_per_group": 45})
    require(isinstance(plan["parser"]["python"], str))
    require(isinstance(plan["targets"], list) and isinstance(plan["excluded_files"], list))
    eligible = []
    for target in plan["targets"]:
        require(isinstance(target["target"], str))
        if "reason" in target:
            require(isinstance(target["reason"], str))
        else:
            integer(target["omitted_cases"])
            eligible.append(target["target"])
    for excluded in plan["excluded_files"]:
        require(isinstance(excluded["path"], str) and isinstance(excluded["reason"], str))
    require(integer(plan["changed"]) == len(plan["targets"]))
    require(integer(plan["skipped"]) == plan["changed"] - len(eligible))
    require(integer(plan["eligible"], 0, 6) == len(eligible))
    groups = plan["groups"]
    require(isinstance(groups, list) and len(groups) <= 7)
    configured = "configuration_sha256" in plan
    if configured:
        hash_value(plan["configuration_sha256"])
        require(groups)
    calls = set()
    for i, group in enumerate(groups):
        reviewed = configured and i == 0
        require(isinstance(group["name"], str) and isinstance(group["target"], str))
        if not reviewed:
            require(group["target"] in eligible and group["adapter"] in ("python", "javascript"))
        require(1 <= len(group["cases"]) <= (40 if reviewed else 12))
        ids = set()
        for case in group["cases"]:
            require(isinstance(case["id"], str) and case["id"] not in ids)
            ids.add(case["id"])
            if reviewed:
                require(case["sources"] in (["configured"], ["configured", "automatic"]))
            else:
                require(case["sources"] == ["automatic"])
            if "automatic" in case["sources"]:
                invocation = case["automatic"] if reviewed else {"target": group["target"], "id": case["id"]}
                key = invocation["target"], invocation["id"]
                require(key[0] in eligible and re.fullmatch(r"auto_([1-9]|1[0-2])", key[1]) and key not in calls)
                calls.add(key)
    require({name for name, _ in calls} == set(eligible))


def read_plan(files, target, base, head, engine, *, decision=False):
    index = decode(files.pop("plan.json"))
    integer(index["version"], 1, 1)
    plan = index["plan"]
    require((plan["target"], plan["base"], plan["head"]) == (target, base, head))
    require(digest(encode(plan)) == index["plan_sha256"])
    require(index["environment_sha256"] == digest(files["environment.json"]))
    check_environment(files["environment.json"], target, base, head, engine)
    check_plan(plan)
    groups = plan["groups"]
    if not groups:
        require(not plan["eligible"] and "configuration_sha256" not in plan)
        files.pop("environment.json")
    reports = []
    for i, (group, result, receipt_hash) in enumerate(zip(groups, index["results"], index["receipt_sha256"], strict=True)):
        path = f"additional/{i}" if i else "."
        prefix = path + "/" if i else ""
        raw = files.pop(prefix + "review.json")
        require(digest(raw) == receipt_hash)
        receipt = decode(raw)
        integer(receipt["version"], 1, 1)
        require((receipt["base"], receipt["head"]) == (base, head) and receipt["overrides"] == {})
        hash_value(receipt["configuration_sha256"])
        environment = files.pop(prefix + "environment.json")
        require(digest(environment) == receipt["environment_sha256"])
        check_environment(environment, target, base, head, engine)
        raw = files.pop(prefix + "report.json")
        require(digest(raw) == receipt["report_sha256"])
        report = decode(raw)
        check_report(report, group, base, head)
        expected = {"path": path, "status": report["status"]}
        if decision or "binding_sha256" in result:
            expected["binding_sha256"] = digest(encode([group, receipt["configuration_sha256"]]))
        expected.update(coverage=report["coverage"], findings=[f["evidence_id"] for f in report["findings"]])
        same(result, expected)
        reports.append(report)
    require(not files)
    totals = coverage([c for r in reports for c in r["cases"]])
    same(index["coverage"], totals)
    status = ("no_eligible_targets" if not reports else
              "observed_difference" if any(r["findings"] for r in reports) else
              "unavailable" if any(r["status"] == "unavailable" for r in reports) else "no_observed_difference")
    require(status == index["status"])
    partial = bool(plan["skipped"] or plan["excluded_files"] or totals["planned"] != totals["comparable"]
                   or any(integer(t.get("omitted_cases", 0)) for t in plan["targets"]))
    require(index["partial"] is partial)
    return index, reports


def preview(data, kind, target, base, head, engine):
    files = read_archive(data)
    if kind == "setup":
        failed = check_environment(files.pop("environment.json"), target, base, head, engine, setup=True)
        require(not files)
        return ("### Undertow · Comparison unavailable\n\nProject setup failed on " + " and ".join(failed)
                + ". Check package versions, manifests and the selected root in setup diagnostics. "
                "No cases ran. Coverage unknown.")
    require(kind == "review")
    index, reports = read_plan(files, target, base, head, engine)
    return render(reports, index["plan"])
