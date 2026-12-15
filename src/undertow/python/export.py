"""Generate standalone pytest source from one reviewed expectation."""

from decimal import InvalidOperation
import hashlib
import json
import math
import keyword

from .discovery import load_probe
from .evidence import report_finding
from .runtime import CONVERT, serializable

ASSERTION = "test_undertow_regression"


def input_literal(kind, value):
    if kind.startswith("list[") and isinstance(value, list):
        return "[" + ", ".join(input_literal(kind[5:-1], item) for item in value) + "]"
    if kind not in CONVERT or not isinstance(value, str):
        raise ValueError("The report contains an unsupported input.")
    number = CONVERT[kind](value)
    if kind == "Decimal":
        if number.is_finite():
            return f"Decimal({ascii(value)})"
    elif kind == "int" or math.isfinite(number):
        return repr(number)
    raise ValueError("The report contains a non-finite input.")


def render(source, kind, finding, expected_side, examples=None):
    if kind != finding["type"] or hashlib.sha256(source).hexdigest() != finding.get("probe_sha256"):
        raise ValueError("The supplied probe differs from the one that produced this finding.")
    if kind == "json":
        name = finding.get("case")
        if name not in examples or json.dumps(examples[name], sort_keys=True) != json.dumps(finding["input"], sort_keys=True):
            raise ValueError("The named input differs from the case in the supplied probe.")
        argument = ascii(examples[name])
    else:
        argument = input_literal(kind, finding["input"])
    return assertion(source, kind, finding, expected_side, argument)


def adoption_draft(call, expectation):
    """Publish a direct call without copying a probe, comments or other inputs."""
    module, function = call
    finding = expectation["finding"]
    if (finding["scenario"]["definition"]["modules"] != [module]
            or not all(name.isascii() and name.isidentifier() and not keyword.iskeyword(name)
                       for name in [*module.split("."), function])):
        raise ValueError("Expected a single public Python call.")
    source = f"from {module} import {function} as probe".encode()
    test = assertion(source, "json", report_finding(finding), expectation["side"], ascii(finding["case"]["input"]))
    return {"assertion_id": ASSERTION, "source": test.decode()}


def assertion(source, kind, finding, expected_side, argument):
    outcome = finding[expected_side]
    lines = ["", "", "", "def test_undertow_regression():"]
    lines.append("    import json")
    if "Decimal" in kind:
        lines.append("    from decimal import Decimal")
    lines.append("")
    if any("raised" in finding[side] for side in ("base", "head")):
        if "raised" in outcome:
            expected = {"raised": outcome["raised"]}
        else:
            expected = {"returned": serializable(outcome["returned"], json_only=True)}
        lines.extend([f"    expected = {ascii(expected)}", "    try:",
                      f"        observed = {{'returned': probe({argument})}}",
                      "    except ImportError:", "        raise",
                      "    except Exception as error:", "        observed = {'raised': type(error).__name__}"])
    else:
        expected = serializable(outcome["returned"], json_only=True)
        lines.extend([f"    expected = {ascii(expected)}", f"    observed = probe({argument})"])
    lines.extend(["    assert json.dumps(observed, sort_keys=True, allow_nan=False) == json.dumps(",
                  "        expected, sort_keys=True", "    )"])
    return source.rstrip() + ("\n".join(lines) + "\n").encode("ascii")


def generate(probe, expectation, *, adopt=False):
    finding = expectation["finding"]
    source, _, kind, examples = load_probe(probe)
    if adopt:
        from .automatic import forwarded_call
        call = forwarded_call(probe, finding["scenario"]["definition"]["modules"])
        if (not call or kind != "json" or hashlib.sha256(source).hexdigest() !=
                finding["scenario"]["definition"]["probe_sha256"] or
                json.dumps(examples[finding["case"]["id"]]) != json.dumps(finding["case"]["input"])):
            raise ValueError("Test adoption requires one direct call.")
        return {"evidence_id": finding["evidence_id"], "draft": adoption_draft(call, expectation)}
    try:
        test = render(source, kind, report_finding(finding), expectation["side"], examples)
    except (InvalidOperation, KeyError, TypeError) as error:
        raise ValueError("Unsupported probe input or outcome.") from error
    compile(test, "test_undertow_regression.py", "exec")
    return {"evidence_id": finding["evidence_id"],
            "draft": {"assertion_id": ASSERTION, "source": test.decode("utf-8")}}
