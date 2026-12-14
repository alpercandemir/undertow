"""Read one reviewed scenario independently of the compared revisions."""

from decimal import Decimal, InvalidOperation
import json
import re

from jsonschema import Draft202012Validator
import yaml

from undertow import resource
from undertow.protocol import MAX_BYTES, validate_request

SCHEMA = resource("schema/undertow-v1.schema.json")
VALIDATOR = Draft202012Validator(json.loads(SCHEMA.read_bytes()))
SCALAR = re.compile(r"null|true|false|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


def checked_float(text):
    number = float(text)
    try:
        if Decimal(text) == Decimal(str(number)):
            return number
    except InvalidOperation:
        pass
    raise ValueError("number cannot round-trip through JSON")


class Loader(yaml.BaseLoader):
    """Keep YAML collections and quoting, resolve only plain JSON scalars."""

    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor or event.tag:
            raise ValueError("anchors, aliases and explicit tags are unsupported")
        return super().compose_node(parent, index)

    def construct_scalar(self, node):
        if node.style is None:
            if not node.value:
                raise ValueError("use null for an empty value")
            if SCALAR.fullmatch(node.value):
                return json.loads(node.value, parse_float=checked_float)
        return node.value

    def construct_mapping(self, node, deep=False):
        result = {}
        for key, value in node.value:
            name = self.construct_object(key)
            if type(name) is not str or name == "<<" or name in result:
                raise ValueError(f"expected a unique string key at line {key.start_mark.line + 1}")
            result[name] = self.construct_object(value)
        return result


def validate(config, *, adapter="command"):
    try:
        error = next(VALIDATOR.iter_errors(config), None)
    except RecursionError:
        raise ValueError("Invalid configuration (nesting limit exceeded)") from None
    if error:
        if adapter is None:
            # Only expose a schema property, never an arbitrary case, env or input key.
            field = next(iter(error.path), "scenario")
            raise ValueError(f"Invalid configuration at {field} ({error.validator})")
        if adapter == "http" or isinstance(config, dict) and "http" in config:
            # Validator messages can include whole request fixtures and argument lists.
            path = list(error.path)
            if path[:1] == ["cases"] and len(path) > 1:
                path[1] = "*"
            location = ".".join(map(str, path)) or "scenario"
            raise ValueError(f"Invalid configuration at {location} ({error.validator})")
        # Give the schema constraint without repeating the rejected value in CLI logs.
        detail = error.validator
        if detail in ("required", "maximum", "minimum", "enum", "const"):
            detail = f"{detail} {error.validator_value}"
        if adapter == "javascript" and error.validator in ("minimum", "maximum") and "cases" in error.path:
            detail = "outside the JavaScript safe integer range"
        raise ValueError(f"Invalid configuration at {error.json_path} ({detail})")
    if adapter is not None and adapter not in config:
        raise ValueError(f"Invalid configuration (expected {adapter} scenario)")
    if "{input}" in config.get("command", []) and any(isinstance(v, str) and "\0" in v for v in config["cases"].values()):
        raise ValueError("Invalid configuration at cases (NUL in literal input)")


def plan(config):
    definition = {key: value for key, value in config.items()
                  if key not in ("name", "cases", "max_findings", "repeats")}
    return {"scenario": {"id": config["name"], "definition": definition},
            "cases": [{"id": key, "input": value} for key, value in config["cases"].items()]}


def load(path, *, adapter="command", **overrides):
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Invalid configuration (exceeds 256 KiB)")
    try:
        config = yaml.load(data.decode("utf-8"), Loader=Loader)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ValueError(f"Invalid configuration YAML{where}") from None
    except (ValueError, RecursionError) as error:
        if adapter in (None, "http"):
            raise ValueError("Invalid configuration YAML") from None
        raise ValueError(f"Invalid configuration ({error})") from None
    validate(config, adapter=adapter)
    config.update(overrides)
    validate(config, adapter=adapter)
    for key in ("version", "timeout_ms", "repeats", "max_findings"):
        if key in config:
            config[key] = int(config[key])
    if "python" in config:
        return config  # The Python worker plans cases from the reviewed probe.
    try:
        validate_request({"protocol_version": 1, "request_id": "0" * 32, "operation": "execute",
                          "timeout_ms": 8000, "params": {"revision": "0" * 64, **plan(config)}})
    except ValueError as error:
        raise ValueError(f"Invalid configuration ({error})") from None
    return config
