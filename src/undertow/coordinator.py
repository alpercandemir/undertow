"""Repeat, isolate and compare ordered cases from v1 adapters."""

from dataclasses import dataclass, field
import json
from pathlib import Path
import subprocess
import tempfile
import time

from . import budget
from .domain import Comparison, Finding, same_observation, verified
from .protocol import ProtocolError
from .reports import MAX_FINDINGS, invocation_id


@dataclass
class Replay:
    comparisons: list[Comparison] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def status(self):
        if self.findings:
            return "observed_difference"
        return "no_observed_difference" if self.comparisons and not self.notes else "unavailable"


def isolated_call(adapter, operation, tree, deadline, **params):
    """Include the fresh copy in the call budget. Never execute in the pristine tree."""
    deadline = min(deadline, time.monotonic() + budget.remaining(30))
    if operation in ("discover", "execute"):
        deadline = min(deadline, time.monotonic() + 8)
    with tempfile.TemporaryDirectory() as directory:
        # Project code can observe its working directory, including the basename.
        working = Path(directory) / "project"
        try:
            subprocess.run(["cp", "-RP", tree.path, working], check=True, stderr=subprocess.PIPE,
                           timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise ProtocolError("execution exceeded the time limit") from None
        except (OSError, subprocess.CalledProcessError):
            raise ProtocolError("could not copy the Git snapshot") from None
        remaining = int((deadline - time.monotonic()) * 1000)
        if remaining <= 0:
            raise ProtocolError("execution exceeded the time limit")
        return adapter.call(operation, snapshot=working, revision=tree.revision, timeout_ms=remaining, **params)


def observe(adapter, tree, scenario, cases, deadline):
    try:
        response = isolated_call(adapter, "execute", tree, deadline, scenario=scenario, cases=cases)
    except budget.Expired:
        return None, "invocation deadline reached"
    except ProtocolError as error:
        reason = str(error).removeprefix("unavailable: ")
        if reason == "adapter deadline exceeded":
            reason = "execution exceeded the time limit"
        return None, reason
    return [item["outcome"] for item in response["cases"]], None


def mark_remaining(records, reason):
    for record in records:
        record.update(disposition="not_evaluated", reason=reason)


def compare(adapter, trees, scenario, cases, deadline, records, limit, repeats):
    runs = []
    for side in ("base", "head"):
        for _ in range(repeats):
            values, reason = observe(adapter, trees[side], scenario, cases, deadline)
            if reason:
                failure = f"{side}: {reason}"
                for record in records:
                    record.update(disposition="unavailable", reason=f"batch failed on {failure}")
                return [], failure
            runs.append(values)

    confirmed = []
    compared = False
    rejected = None
    observations = zip(cases, *runs, strict=True)
    for index, (case, *values) in enumerate(observations):
        if time.monotonic() >= deadline:
            mark_remaining(records[index:], "comparison time limit reached")
            return confirmed, "the comparison reached its time limit"
        record = records[index]
        batches = {"base": values[:repeats], "head": values[repeats:]}
        unavailable = [f"{side}: {value['unavailable']}"
                       for side, batch in batches.items() for value in batch if "unavailable" in value]
        if unavailable:
            rejected = ", ".join(dict.fromkeys(unavailable))
            record.update(disposition="unavailable", reason=rejected)
            continue
        unstable = [side for side, batch in batches.items()
                    if any(not same_observation(batch[0], other) for other in batch[1:])]
        if unstable:
            record.update(disposition="unstable", reason=f"{' and '.join(unstable)} results changed on repeat")
            continue
        base, head = batches["base"][0], batches["head"][0]
        unsupported = [f"{side}: unsupported result ({result['unsupported']})"
                       for side, result in (("base", base), ("head", head)) if "unsupported" in result]
        if unsupported:
            record.update(disposition="unsupported", reason=", ".join(unsupported))
            continue
        if same_observation(base, head):
            record.update(disposition="unchanged", reason="stable results match")
            budget.comparable()
            compared = True
            continue
        if record["base"] == record["head"]:
            rejected = "different observations of the same revision"
            record.update(disposition="unconfirmed", reason=rejected)
            continue
        isolated_base, base_reason = observe(adapter, trees["base"], scenario, [case], deadline)
        isolated_head, head_reason = observe(adapter, trees["head"], scenario, [case], deadline)
        if base_reason or head_reason:
            side, reason = ("base", base_reason) if base_reason else ("head", head_reason)
            rejected = f"{side}: {reason}"
            record.update(disposition="unconfirmed", reason=f"confirmation failed on {rejected}")
            if time.monotonic() >= deadline:
                mark_remaining(records[index + 1:], "comparison time limit reached")
                break
            continue
        if same_observation(isolated_base[0], base) and same_observation(isolated_head[0], head):
            record.update(disposition="confirmed_difference", reason="difference reproduced with the input alone")
            budget.comparable()
            confirmed.append((record, base, head))
            if len(confirmed) == limit:
                mark_remaining(records[index + 1:], f"per-target finding limit reached ({limit})")
                break
            continue
        rejected = "the difference did not reproduce with the input alone"
        record.update(disposition="unconfirmed", reason=rejected)
    return confirmed, None if confirmed else rejected or (None if compared else "no stable, comparable result")


def replay(adapter, trees, plans=None, *, limit=1, repeats=2, evidence_id=invocation_id):
    if type(repeats) is not int or not 2 <= repeats <= 5:
        raise ValueError("Expected 2 to 5 runs per revision.")
    if not 1 <= limit <= MAX_FINDINGS:
        raise ValueError(f"Expected a finding limit between 1 and {MAX_FINDINGS}.")
    deadline = time.monotonic() + budget.remaining(45)
    result = Replay()
    if plans is None:
        if "discover" not in adapter.operations:
            raise ProtocolError("Adapter requires explicit cases.")
        plans = isolated_call(adapter, "discover", trees["head"], deadline)["suggestions"]
    for plan in plans:
        scenario, cases = plan["scenario"], plan["cases"]
        records = [{"scenario": scenario, "case": case, "base": trees["base"].revision,
                    "head": trees["head"].revision} for case in cases]
        result.comparisons.extend(records)
        if time.monotonic() >= deadline:
            mark_remaining(records, "comparison time limit reached")
            result.notes.append(f"{scenario['id']}: the comparison reached its time limit.")
            continue
        confirmed, reason = compare(adapter, trees, scenario, cases, deadline, records, limit, repeats)
        for record, base, head in confirmed:
            finding = {"scenario": scenario, "case": record["case"],
                       "base": {"revision": record["base"], "observation": base},
                       "head": {"revision": record["head"], "observation": head}}
            finding["evidence_id"] = record["evidence_id"] = evidence_id(finding)
            result.findings.append(finding)
        if reason:
            result.notes.append(f"{scenario['id']}: {reason}.")
    return result


def verify_and_save(adapter, trees, expectation, draft, destination, *, include_proofs=False):
    """Save only the source bound to two proofs. Write the verification record first."""
    finding = expectation["finding"]
    proofs = {"expectation": expectation, "draft": draft}
    outcomes = {}
    for side in ("base", "head"):
        try:
            proof = isolated_call(adapter, "verify", trees[side], time.monotonic() + 30,
                                  expectation=expectation, draft=draft)
        except ProtocolError as error:
            proofs[side] = {"unavailable": str(error)}
            outcomes[side] = "timeout" if str(error) in ("adapter deadline exceeded",
                                                        "execution exceeded the time limit") else "unavailable"
            continue
        proofs[side] = proof
        if proof["status"] == "pass":
            outcomes[side] = "pass"
        elif same_observation(proof["actual"], finding[side]["observation"]):
            outcomes[side] = "fail"
        else:
            outcomes[side] = "unavailable"
    record = {"evidence_id": finding["evidence_id"], "expect": expectation["side"], "verified": verified(proofs),
              "base_sha": finding["base"]["revision"], "head_sha": finding["head"]["revision"], **outcomes}
    if include_proofs:
        record["proofs"] = {side: proofs[side] for side in ("base", "head")}
        diagnostics = record["diagnostics"] = {}
        for side, proof in record["proofs"].items():
            required = "pass" if side == expectation["side"] else "fail"
            if "unavailable" in proof:
                diagnostics[side] = proof["unavailable"]
            elif outcomes[side] == "unavailable":
                diagnostics[side] = "The assertion saw a different value from the recorded observation."
            elif outcomes[side] != required:
                diagnostics[side] = f"Expected {required}, got {outcomes[side]}."
    (destination.parent / "verification.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if record["verified"]:
        with destination.open("xb") as saved:
            saved.write(draft["source"].encode("utf-8"))
    return record
