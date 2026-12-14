"""Find changed functions and plan typed inputs without importing the project."""

import ast
from decimal import Decimal
import hashlib
import json
import keyword
import os
from pathlib import Path

from ..git import path_in_snapshot
from ..reports import MAX_TARGETS

SCALAR_TYPES = {"int", "float", "Decimal"}
MAX_FILES = 12


def functions(source):
    return {node.name: node for node in ast.parse(source).body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")}


def parameter_type(function):
    args = function.args
    positional = args.posonlyargs + args.args
    if not single_argument(function):
        return None
    annotation = positional[0].annotation
    if isinstance(annotation, ast.Name) and annotation.id in SCALAR_TYPES:
        return annotation.id
    if (isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name)
            and annotation.value.id == "list" and isinstance(annotation.slice, ast.Name)
            and annotation.slice.id in SCALAR_TYPES):
        return f"list[{annotation.slice.id}]"
    return None


def single_argument(function):
    args = function.args
    return (len(args.posonlyargs + args.args) == 1 and not args.vararg and not args.kwonlyargs
            and not args.kwarg and not function.decorator_list)


def named_cases(tree):
    declarations = [node.value for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
                    and any(isinstance(target, ast.Name) and target.id == "CASES"
                            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]))]
    if not declarations:
        return None
    if len(declarations) != 1 or not isinstance(declarations[0], ast.Dict):
        raise ValueError("Define CASES once as a literal dictionary of names and JSON inputs.")
    table = declarations[0]
    if not 1 <= len(table.keys) <= 40:
        raise ValueError("Supply between 1 and 40 named cases.")
    examples = {}
    for key, value in zip(table.keys, table.values):
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            raise ValueError("Each case needs a literal string name.")
        name = key.value
        if not name.strip() or not name.isprintable() or len(name) > 80 or name in examples:
            raise ValueError("Use unique, printable case names of 1 to 80 characters.")
        try:
            argument = ast.literal_eval(value)
            encoded = json.dumps(argument, allow_nan=False)
            if json.loads(encoded) != argument:
                raise ValueError
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError(f"Case {name!r} needs a literal JSON input.") from error
        examples[name] = argument
    return examples


def load_probe(path):
    if path.suffix != ".py" or path.stat().st_size > 128 * 1024:
        raise ValueError("Supply a Python probe of at most 128 KiB.")
    source = path.read_bytes()
    tree = ast.parse(source)
    probe = next((node for node in reversed(tree.body)
                  if isinstance(node, ast.FunctionDef) and node.name == "probe"), None)
    kind = parameter_type(probe) if probe else None
    if kind:
        return source, probe, kind, None
    examples = named_cases(tree)
    if probe and single_argument(probe) and examples is not None:
        return source, probe, "json", examples
    raise ValueError("Define probe(value) with a CASES dictionary or a supported numeric or list annotation.")


def executable_body(function):
    body = function.body
    if ast.get_docstring(function) is not None:
        body = body[1:]
    return tuple(ast.dump(node) for node in body)


def targets(changed, snapshots):
    paths = []
    for name in os.fsdecode(changed).split("\0"):
        path = Path(name)
        if path.suffix != ".py" or path.name in {"__init__.py", "conftest.py"}:
            continue
        if any(not part.isidentifier() or part in {"test", "tests"} or part.startswith("test_")
               for part in (*path.parts[:-1], path.stem)) or path.stem.endswith("_test"):
            continue
        paths.append(path)
    for path in paths[:MAX_FILES]:
        try:
            files = [path_in_snapshot(snapshot, path) for snapshot in snapshots]
            if any(file.stat().st_size > 128 * 1024 for file in files):
                continue
            old, new = (functions(file.read_bytes()) for file in files)
        except (OSError, SyntaxError, ValueError):
            continue
        for name, after in new.items():
            before = old.get(name)
            kind = parameter_type(after)
            if kind and before and kind == parameter_type(before) and executable_body(before) != executable_body(after):
                yield path, before, after, kind


def cases(kind, before, after):
    if kind.startswith("list["):
        numbers = range(1, 11) if kind == "list[int]" else (
            Decimal(cents) / 100 for cents in (*range(100, 200, 5), *range(101, 200))
        )
        values = list(dict.fromkeys(str(number) for number in numbers))
        return [[number] * size for size in (1, 2, 3) for number in values]

    step = Decimal("0.01") if kind != "int" else 1
    values = []
    for function in (before, after):
        for node in ast.walk(function):
            if isinstance(node, ast.Compare):
                for operand in (node.left, *node.comparators):
                    if type(getattr(operand, "value", None)) in {int, float}:
                        number = Decimal(str(operand.value))
                        if number.is_finite() and abs(number) <= 10**9:
                            values.extend((number, number - step, number + step))
    values.extend((0, 1, -1, 2, 10, 100))
    if kind == "int":
        values = [int(value) for value in values if value == int(value)]
    return list(dict.fromkeys(str(value) for value in values))[:40]


def suggestion(label, definition, inputs, names=None):
    cases = [{"id": names[index] if names else f"{label}#{index}", "input": value}
             for index, value in enumerate(inputs)]
    return {"scenario": {"id": label, "definition": definition}, "cases": cases}


def discover(probe, modules, base_tree, changes):
    if probe:
        source, function, kind, examples = load_probe(probe)
        definition = {"type": kind, "modules": modules, "probe_sha256": hashlib.sha256(source).hexdigest()}
        inputs = list(examples.values()) if examples else cases(kind, function, function)
        return [suggestion(f"{probe.name}::probe", definition, inputs, list(examples or {}))]
    if not base_tree or not changes:
        return []
    selected = list(targets(changes.read_bytes(), (base_tree, Path.cwd())))[:MAX_TARGETS]
    return [suggestion(f"{path.as_posix()}::{after.name}",
                       {"path": path.as_posix(), "name": after.name, "type": kind},
                       cases(kind, before, after)) for path, before, after, kind in selected]


def suggestions(changed, trees):
    """Turn eligible declarations into editable probes for the existing exporter."""
    selected = targets(changed, (trees["base"].path, trees["head"].path))
    for path, before, function, kind in selected:
        parts = path.with_suffix("").parts
        module = ".".join(parts[1:] if parts[0] == "src" else parts)
        if (not module.isascii() or any(keyword.iskeyword(part) for part in module.split("."))
                or not function.name.isascii() or len(function.name) > 80):
            continue
        label = f"{path}::{function.name}"
        probe = f"from {module} import {function.name} as _target\n"
        if "Decimal" in kind:
            probe += "from decimal import Decimal\n"
        parameter = f"value: {kind}"
        if kind in ("int", "float"):
            # A forwarding function alone would hide the caller's thresholds.
            values = cases(kind, before, function)
            examples = {f"sample_{i}": (int(v) if kind == "int" else float(v))
                        for i, v in enumerate(values, 1)}
            probe += f"\nCASES = {examples!r}\n"
            parameter = "value"
        probe += f"\n\ndef probe({parameter}):\n    return _target(value)\n"
        yield label, {"version": 1, "name": function.name,
                      "python": {"probe": "./undertow_probe.py", "modules": [module]}}, probe
