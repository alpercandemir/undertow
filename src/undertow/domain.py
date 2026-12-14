"""Language-independent evidence. Values have plain JSON representations."""

import hashlib
import json
from typing import Literal, NewType, NotRequired, TypedDict

Revision = NewType("Revision", str)
Value = None | bool | int | float | str | list["Value"] | dict[str, "Value"]


class Scenario(TypedDict):
    id: str
    definition: dict[str, Value]


class Case(TypedDict):
    id: str
    input: Value


class Returned(TypedDict):
    returned: Value


class Raised(TypedDict):
    raised: str


class Exit(TypedDict):
    status: int
    stdout: NotRequired[str]
    stderr: NotRequired[str]
    json: NotRequired[Value]


class Exited(TypedDict):
    exit: Exit


class Unsupported(TypedDict):
    unsupported: str


class Unavailable(TypedDict):
    unavailable: str


Observation = Returned | Raised | Exited
Outcome = Observation | Unsupported | Unavailable


def same_observation(left: Observation, right: Observation) -> bool:
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


class Comparison(TypedDict):
    scenario: Scenario
    case: Case
    base: Revision
    head: Revision
    disposition: Literal["unchanged", "confirmed_difference", "unsupported", "unstable",
                         "unconfirmed", "unavailable", "not_evaluated"]
    reason: str
    evidence_id: NotRequired[str]


class Evidence(TypedDict):
    revision: Revision
    observation: Observation


class Finding(TypedDict):
    """Only the coordinator can establish repeatability and isolated reproduction."""

    evidence_id: str
    scenario: Scenario
    case: Case
    base: Evidence
    head: Evidence


class Expectation(TypedDict):
    finding: Finding
    side: Literal["base", "head"]


class Draft(TypedDict):
    source: str
    assertion_id: str


class Proof(TypedDict):
    revision: Revision
    evidence_id: str
    draft_sha256: str
    assertion_id: str
    status: Literal["pass", "assertion_failed"]
    actual: NotRequired[Observation]


class Verification(TypedDict):
    expectation: Expectation
    draft: Draft
    base: Proof | Unavailable
    head: Proof | Unavailable


def matches_draft(proof: Proof, finding: Finding, draft: Draft) -> bool:
    return (proof["evidence_id"] == finding["evidence_id"]
            and proof["assertion_id"] == draft["assertion_id"]
            and proof["draft_sha256"] == hashlib.sha256(draft["source"].encode("utf-8")).hexdigest())


def verified(record: Verification) -> bool:
    """Check two validated proofs. A draft alone never establishes verification."""
    expectation = record["expectation"]
    finding = expectation["finding"]
    draft = record["draft"]
    for side in ("base", "head"):
        proof = record[side]
        if "unavailable" in proof:
            return False
        if proof["revision"] != finding[side]["revision"] or not matches_draft(proof, finding, draft):
            return False
        if side == expectation["side"]:
            if proof["status"] != "pass":
                return False
        elif (proof["status"] != "assertion_failed"
              or not same_observation(proof["actual"], finding[side]["observation"])):
            return False
    return True
