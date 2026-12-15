"""Invoke Python probes and direct targets and format their calls for review."""

from decimal import Decimal
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import sys


CONVERT = {"int": int, "float": float, "Decimal": Decimal}


def serializable(value, depth=0, *, json_only=False):
    kind = type(value)
    if value is None or kind in {bool, int}:
        return value
    if kind is float and math.isfinite(value):
        return value
    if not json_only and kind is Decimal and value.is_finite():
        return str(value)
    if kind is str and len(value) <= 160:
        return value
    if depth < 2 and (kind is list or not json_only and kind is tuple) and len(value) <= 12:
        return [serializable(item, depth + 1, json_only=json_only) for item in value]
    if (depth < 2 and kind is dict and len(value) <= 12
            and all(type(key) is str and len(key) <= 80 for key in value)):
        return {key: serializable(item, depth + 1, json_only=json_only) for key, item in value.items()}
    raise ValueError("Unsupported result")


def bounded_result(result):
    if len(json.dumps(result)) > 400:
        return {"unsupported": "result exceeds 400 characters"}
    return result


def invoke(function, argument, *, json_only=False):
    try:
        value = function(argument)
    except ImportError:
        # A missing dependency can surface on the first call as well as at module load.
        raise
    except Exception as error:
        return bounded_result({"raised": type(error).__name__})
    try:
        return bounded_result({"returned": serializable(value, json_only=json_only)})
    except (ValueError, OverflowError):
        return {"unsupported": "result outside supported types or limits"}


def load_function(request, root):
    if "probe" in request:
        return runpy.run_path(request["probe"])[request["name"]]
    source = root / request["path"]
    if not source.resolve().is_relative_to(root):
        raise ImportError("Module outside snapshot")
    relative = source.relative_to(root / "src") if source.is_relative_to(root / "src") else source.relative_to(root)
    module = importlib.import_module(".".join(relative.with_suffix("").parts))
    if Path(module.__file__).resolve() != source:
        raise ImportError("Import did not resolve to the selected module")
    return getattr(module, request["name"])


def loaded_from_snapshot(name, root):
    module = sys.modules.get(name)
    filename = getattr(module, "__file__", None)
    return isinstance(filename, str) and Path(filename).resolve().is_relative_to(root)


def invocation(finding):
    name = finding["target"].rsplit("::", 1)[1]
    kind = finding["type"]
    argument = finding["input"]
    if kind == "json":
        argument = ascii(argument)
    elif isinstance(argument, list):
        argument = "[" + ", ".join(literal(kind[5:-1], value) for value in argument) + "]"
    else:
        argument = literal(kind, argument)
    return f"{name}({argument})"


def literal(kind, value):
    if kind == "float":
        return repr(float(value))
    return f"Decimal({json.dumps(value)})" if kind == "Decimal" else value


def execute(scenario, cases, probe, directory):
    definition = scenario["definition"]
    inputs = [case["input"] for case in cases]
    if probe:
        source = probe.read_bytes()
        if hashlib.sha256(source).hexdigest() != definition.get("probe_sha256"):
            raise ValueError("The supplied probe differs from the one that produced this finding.")
        copy = directory / "probe.py"
        copy.write_bytes(source)
        request = {"probe": str(copy), "name": "probe", "modules": definition["modules"]}
    else:
        request = {"path": definition["path"], "name": definition["name"]}
    try:
        results = evaluate(dict(request, type=definition["type"], inputs=inputs), Path.cwd())
    except (Exception, SystemExit):
        raise ValueError("the module could not be loaded or the probe did not finish") from None
    if isinstance(results, dict):
        module = results["unverified_probe_module"]
        raise ValueError(f"probe module {module!r} was not loaded from the Git snapshot")
    return [{"id": case["id"], "outcome": observation}
            for case, observation in zip(cases, results, strict=True)]


def use_snapshot(root, *, verifying=False):
    # The one-shot worker may itself be reviewing Undertow. Keep its bootstrap
    # path and already imported package out of the project's import resolution.
    bootstrap = str(Path(__file__).resolve().parents[2])
    # Remove only the worker's insertion. A wheel shares the interpreter's
    # original site-packages entry with the project's dependencies.
    if sys.path and sys.path[0] == bootstrap:
        sys.path.pop(0)
    if runtime := os.environ.pop("UNDERTOW_RUNTIME", None):
        runtime = Path(runtime)
        packages = shutil.copytree(runtime / "packages", root.parent / "packages")
        root = root / (runtime / "root").read_text()
        # One-shot workers have already validated the frame. Drop the engine's
        # import paths and module cache before importing the application.
        engine = {bootstrap, *(path for path in sys.path if Path(path).name == "site-packages")}
        sys.path[:] = [path for path in sys.path if path not in engine] + [str(packages)]
        for name, module in list(sys.modules.items()):
            if verifying and name.partition(".")[0] in {"pytest", "_pytest", "pluggy", "iniconfig", "packaging"}:
                continue
            filename = getattr(module, "__file__", None)
            if filename and any(filename.startswith(path + os.sep) for path in engine):
                del sys.modules[name]
    sys.path[:0] = [str(root / "src"), str(root)]
    for name in list(sys.modules):
        if name == "undertow" or name.startswith("undertow."):
            del sys.modules[name]


def evaluate(request, root):
    use_snapshot(root)
    function = load_function(request, root)
    kind = request["type"]
    if kind == "json":
        arguments = request["inputs"]
    elif kind.startswith("list["):
        convert = CONVERT[kind[5:-1]]
        arguments = [[convert(item) for item in value] for value in request["inputs"]]
    else:
        arguments = list(map(CONVERT[kind], request["inputs"]))
    modules = request.get("modules", [])
    results = []
    for argument in arguments:
        results.append(invoke(function, argument, json_only=bool(modules)))
        for name in modules:
            if not loaded_from_snapshot(name, root):
                return {"unverified_probe_module": name}
    return results


def legacy_main():
    request_path, result_path, snapshot = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    root = Path.cwd()
    # Copy inside the timed process so snapshot preparation shares the worker budget.
    shutil.copytree(snapshot, root, symlinks=True, dirs_exist_ok=True)
    result_path.write_text(json.dumps(evaluate(request, root), sort_keys=True), encoding="utf-8")
