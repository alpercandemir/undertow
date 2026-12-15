"""Run programs inside the adapter's disposable snapshot."""

import json
import os
from pathlib import Path
import shutil
import tempfile

from undertow.protocol import checked_float, encode, unique_object
from .process import Unavailable, run


def environment(directory, definition):
    path = os.pathsep.join(part for part in os.get_exec_path() if os.path.isabs(part))
    home = directory / "home"
    tmp = directory / "tmp"
    home.mkdir()
    tmp.mkdir()
    env = {"PATH": path or os.defpath, "LC_ALL": "C.UTF-8", "HOME": str(home), "TMPDIR": str(tmp)}
    if runtime := os.getenv("UNDERTOW_RUNTIME"):
        packages = Path(runtime) / "packages"
        if packages.is_dir():
            env["PYTHONPATH"] = str(shutil.copytree(packages, directory / "packages"))
    return {**env, **definition.get("env", {})}


def check_paths(argv, tree, *, preparing=False):
    # Only configured paths denote project files. Input strings are opaque.
    for index, arg in enumerate(argv):
        if not arg.startswith("./"):
            continue
        path = tree / arg
        try:
            if not path.resolve().is_relative_to(tree.resolve()):
                raise Unavailable("path leaves the snapshot")
            if (not preparing or index == 0) and not path.is_file():
                raise Unavailable("expected a regular file inside the prepared snapshot")
        except (OSError, RuntimeError):
            raise Unavailable("could not resolve snapshot path") from None


def prepare(definition, deadline):
    with tempfile.TemporaryDirectory() as directory:
        env = environment(Path(directory), definition)
        for index, argv in enumerate(definition.get("prepare", []), 1):
            try:
                check_paths(argv, Path.cwd(), preparing=True)
                result = run(argv, Path.cwd(), env, definition.get("timeout_ms", 2000), deadline)
                if result.returncode:
                    raise Unavailable(f"exited with status {result.returncode}")
            except Unavailable as error:
                raise Unavailable(f"preparation step {index}: {error}") from None


def structured(data):
    value = json.loads(data.decode(), object_pairs_hook=unique_object, parse_float=checked_float)
    encode(value)  # Reject non-finite, unencodable or deeply nested output before filtering.
    return value


def observation(result, compare):
    fields = {"status": result.returncode}
    if compare.get("stderr") != "ignore":
        fields["stderr"] = result.stderr.decode()
    mode = compare.get("stdout", "text")
    if mode == "text":
        fields["stdout"] = result.stdout.decode()
    elif mode == "json":
        try:
            value = structured(result.stdout)
        except (ValueError, RecursionError):
            raise Unavailable("invalid or unsupported JSON on stdout") from None
        if compare.get("ignore_json"):
            if not isinstance(value, dict):
                raise Unavailable("ignore_json requires a JSON object on stdout")
            for name in compare["ignore_json"]:
                value.pop(name, None)
        fields["json"] = value
    return {"exit": fields}


def execute(definition, value, deadline):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    substitutions = {"{input}": value if isinstance(value, str) else encoded, "{json}": encoded}
    command = definition["command"]
    argv = [substitutions.get(arg, arg) for arg in command]
    try:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tree = shutil.copytree(Path.cwd(), root / "project", symlinks=True)
            check_paths(command, tree)
            result = run(argv, tree, environment(root, definition), definition.get("timeout_ms", 2000), deadline)
            return observation(result, definition.get("compare", {}))
    except UnicodeDecodeError:
        return {"unavailable": "expected UTF-8 output"}
    except Unavailable as error:
        return {"unavailable": str(error)}
    except (OSError, RuntimeError):
        return {"unavailable": "could not prepare an isolated snapshot"}
