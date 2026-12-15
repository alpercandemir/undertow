"""Coordinator side of the Undertow adapter protocol."""

from contextlib import suppress
from decimal import Decimal, InvalidOperation
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import uuid

from jsonschema import Draft202012Validator

from . import budget, resource
from .domain import matches_draft, same_observation

MAX_BYTES = 256 * 1024
SCHEMA = json.loads(resource("protocol/v1.schema.json").read_bytes())


def validator(kind):
    return Draft202012Validator({"$defs": SCHEMA["$defs"], "$ref": f"#/$defs/{kind}"})


REQUEST = validator("request")
RESPONSE = validator("response")


class ProtocolError(ValueError):
    """The operation produced no usable evidence."""


def check_shape(frame, kind, schema):
    # JSON Schema treats 1.0 as an integer. Version tags use the integer spelling.
    if isinstance(frame, dict) and type(frame.get("protocol_version")) is not int:
        raise ProtocolError(f"invalid {kind} protocol_version")
    error = next(schema.iter_errors(frame), None)
    if error:
        location = ".".join(map(str, error.path)) or "envelope"
        raise ProtocolError(f"invalid {kind} at {location} ({error.validator})")


def check_value(value, depth=0):
    if depth > 64:
        raise ProtocolError("JSON nesting limit exceeded")
    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ProtocolError("expected a string key")
            check_value(item, depth + 1)
    elif type(value) is list:
        for item in value:
            check_value(item, depth + 1)
    elif value is not None and type(value) not in (bool, int, float, str):
        raise ProtocolError("unsupported non-JSON value")


def encode(frame):
    check_value(frame)
    try:
        data = json.dumps(frame, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except ValueError as error:
        raise ProtocolError("unsupported JSON value") from error
    if len(data) > MAX_BYTES:
        raise ProtocolError("message exceeds size limit")
    return data


def unique_ids(items):
    if len({item["id"] for item in items}) != len(items):
        raise ProtocolError("duplicate case ID")


def validate_request(request):
    """Validate a v1 request and return its wire bytes before launching a worker."""
    data = encode(request)
    check_shape(request, "request", REQUEST)
    if request["operation"] == "execute":
        unique_ids(request["params"]["cases"])
    if request["operation"] in ("generate", "verify"):
        params = request["params"]
        finding = params["expectation"]["finding"]
        base, head = finding["base"], finding["head"]
        if base["revision"] == head["revision"] or same_observation(base["observation"], head["observation"]):
            raise ProtocolError("expected a difference across distinct revisions")
        if request["operation"] == "verify" and params["revision"] not in (base["revision"], head["revision"]):
            raise ProtocolError("revision outside finding")
    return data


def validate_response(request, response):
    """Require a successful response correlated with a previously validated request."""
    encode(response)
    if isinstance(response, dict):
        for key in ("request_id", "operation"):
            if response.get(key) != request[key]:
                raise ProtocolError(f"wrong {key}")
    check_shape(response, "response", RESPONSE)
    if "error" in response:
        error = response["error"]
        raise ProtocolError(f"{error['code']}: {error['reason']}")
    if request["operation"] == "capabilities":
        return
    params, result = request["params"], response["result"]
    if request["operation"] == "generate":
        if result["evidence_id"] != params["expectation"]["finding"]["evidence_id"]:
            raise ProtocolError("wrong evidence ID")
        return
    if result["revision"] != params["revision"]:
        raise ProtocolError("wrong revision")
    if request["operation"] == "verify":
        if not matches_draft(result, params["expectation"]["finding"], params["draft"]):
            raise ProtocolError("proof does not match finding and draft")
        return
    if request["operation"] == "discover":
        for suggestion in result["suggestions"]:
            unique_ids(suggestion["cases"])
        return
    if result["scenario_id"] != params["scenario"]["id"]:
        raise ProtocolError("wrong scenario")
    if [item["id"] for item in result["cases"]] != [case["id"] for case in params["cases"]]:
        raise ProtocolError("missing, duplicate or out-of-order case IDs")


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ProtocolError("duplicate JSON key")
    return obj


def checked_float(text):
    """Reject precision loss before the original JSON token is discarded."""
    number = float(text)
    try:
        if math.isfinite(number) and Decimal(text) == Decimal(str(number)):
            return number
    except InvalidOperation:
        pass
    raise ProtocolError("number cannot round-trip through JSON")


def read_frame(path, kind):
    if not path.is_file() or path.is_symlink():
        raise ProtocolError(f"missing regular {kind} file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ProtocolError(f"{kind} exceeds size limit")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_float=checked_float, parse_constant=checked_float)
    except ProtocolError:
        raise
    except (ValueError, RecursionError) as error:
        raise ProtocolError(f"malformed JSON {kind}") from error


def read_request(path):
    request = read_frame(path, "request")
    validate_request(request)
    return request


def read_response(path):
    return read_frame(path, "response")


class Adapter:
    """One capability handshake, then a fresh process per call. The caller owns snapshots."""

    def __init__(self, command):
        self.command = tuple(command)
        self.operations = frozenset(self.call("capabilities")["operations"])

    def call(self, operation, *, snapshot=None, timeout_ms=8000, **params):
        if operation != "capabilities" and operation not in self.operations:
            raise ProtocolError(f"unsupported operation: {operation}")
        request = {"protocol_version": 1, "request_id": uuid.uuid4().hex,
                   "operation": operation, "timeout_ms": timeout_ms, "params": params}
        data = validate_request(request)
        deadline = time.monotonic() + budget.remaining(timeout_ms / 1000)
        response = self._exchange(data, snapshot, deadline, params.get("revision"))
        budget.remaining(1)
        validate_response(request, response)
        return response["result"]

    def _exchange(self, data, snapshot, deadline, revision):
        env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8"}
        if snapshot and revision and "UNDERTOW_SETUP" in os.environ:
            env["UNDERTOW_RUNTIME"] = str(Path(os.environ["UNDERTOW_SETUP"]) / revision)
        try:
            with tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "request.json"
                target = Path(directory) / "response.json"
                source.write_bytes(data)
                with subprocess.Popen([*self.command, source, target], cwd=snapshot or directory,
                                      env=env,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, start_new_session=True) as process:
                    try:
                        process.wait(timeout=max(0, deadline - time.monotonic()))
                    except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                        # Let the adapter unwind separately managed program groups.
                        process.terminate()
                        with suppress(subprocess.TimeoutExpired):
                            process.wait(timeout=0.25)
                        with suppress(ProcessLookupError):
                            os.killpg(process.pid, signal.SIGKILL)
                        if isinstance(error, KeyboardInterrupt):
                            raise
                        raise ProtocolError("adapter deadline exceeded") from None
                if process.returncode:
                    raise ProtocolError(f"adapter exited with status {process.returncode}")
                return read_response(target)
        except OSError as error:
            raise ProtocolError("adapter process or file unavailable") from error
