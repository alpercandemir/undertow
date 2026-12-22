"""Write one observed call as the test a person would write, or explain why that is not possible."""

import ast
import builtins
import keyword
from pathlib import Path

from .nearby import parse

MAX_RESULT = 500  # characters


class Unwritable(ValueError):
    """A call has no simple form as code."""


def literal(text):
    """Return whether text is a plain value, and the value."""
    try:
        return True, ast.literal_eval(text)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return False, None


def definition(tree, name):
    """Find a function or method by its qualified name."""
    node = tree
    for part in name.split("."):
        node = next((child for child in node.body if getattr(child, "name", None) == part), None)
        if not hasattr(node, "body"):
            return None
    return node


def check(finding, definitions):
    """Refuse a call that needs more than plain values."""
    name = finding["function"].split("::")[1]
    owner = name.rpartition(".")[0]
    if "<locals>" in name:
        raise Unwritable("it is defined inside another function")
    if owner:
        shared = any(isinstance(item, ast.Name) and item.id in ("staticmethod", "classmethod")
                     for node in definitions for item in getattr(node, "decorator_list", ()))
        raise Unwritable(f"it belongs to the class {owner}" if shared else f"it needs a {owner} object")
    if name.startswith("test"):
        raise Unwritable("pytest would run the function itself as a test")
    if any(isinstance(node, ast.AsyncFunctionDef) for node in definitions):
        raise Unwritable("it is an async function")
    if any(finding[side].startswith("yields ") for side in ("before", "after")):
        raise Unwritable("it yields its results one at a time")
    if finding["arguments"] is None or parse(finding["arguments"]) is None:
        raise Unwritable("its arguments are not short, plain values")
    if "<tmp>" in finding["arguments"]:
        raise Unwritable("its arguments name a temporary file")
    if "<port>" in finding["arguments"]:
        raise Unwritable("its arguments contain a port that the system picked")


def importing(name, path, tests):
    """Import a name the way the project's own tests do. Otherwise use its path without src."""
    parts = [part for part in Path(path).with_suffix("").parts if part != "__init__"]
    modules = [".".join(parts[start:]) for start in range(len(parts))]
    nodes = [node for tree in tests for node in ast.walk(tree)]
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and not node.level and any(
                alias.name == name and alias.asname in (None, name) for alias in node.names):
            return node.module
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and not node.level:
            found = [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
        else:
            found = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
        if used := next((module for module in found if module in modules), None):
            return used
    module = modules[len(parts) > 1 and parts[0] == "src"] if modules else ""
    if not module or not all(part.isidentifier() and not keyword.iskeyword(part) for part in module.split(".")):
        raise Unwritable(f"{path} cannot be imported by name")
    return module


def assertion(call, kept, other):
    """Compare the kept result so that the other one fails, even when Python considers the two equal."""
    plain, value = literal(kept)
    if not plain or len(kept) > MAX_RESULT:
        raise Unwritable("the result to keep is not a short, plain value")
    if value is None or isinstance(value, bool):
        return [f"assert {call} is {kept}"]
    comparable, opposite = literal(other)
    if other.startswith("raises ") or comparable and value != opposite:
        return [f"assert {call} == {kept}"]
    if comparable and type(value) is type(opposite):
        return [f"assert repr({call}) == {kept!r}"]
    return [f"result = {call}", f"assert result == {kept}", f"assert type(result) is {type(value).__name__}"]


def draft(finding, side, tests, trees):
    """Return a function that writes the test under a given name.

    tests and trees are parsed files: the project's test that made the call, and the called module on each commit.
    """
    path, name = finding["function"].split("::")
    check(finding, [definition(tree, name) for tree in trees])
    kept, other = (finding[key] for key in (("before", "after") if side == "before" else ("after", "before")))
    call = f"{name}({finding['arguments']})"
    imports = {importing(name, path, tests): [name]}
    if kept.startswith("raises "):
        error = kept.removeprefix("raises ")
        if not isinstance(getattr(builtins, error, None), type):
            if any(definition(tree, error) is None for tree in trees):
                raise Unwritable(f"{path} does not define the exception {error}")
            imports.setdefault(importing(error, path, tests), []).append(error)
        body = [f"with pytest.raises({error}):", f"    {call}"]
    else:
        body = assertion(call, kept, other)
    lines = ["import pytest", ""] if kept.startswith("raises ") else []
    lines += [f"from {module} import {', '.join(sorted(names))}" for module, names in sorted(imports.items())]

    def write(test):
        return "\n".join([*lines, "", "", f"def {test}():", *(f"    {line}" for line in body)]) + "\n"

    return write
