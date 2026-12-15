"""Read declaration pairs and build disposable forwarding probes for Actions."""

import ast
import keyword
import re
from pathlib import Path

from ..preparation import Gap, project_root
from .project import MANIFESTS, UNSUPPORTED
from .discovery import executable_body, single_argument


def inputs(before, after):
    kinds = []
    for node in (before, after):
        if not isinstance(node, ast.FunctionDef) or not single_argument(node):
            return []
        param, = node.args.posonlyargs + node.args.args
        kinds.append(ast.unparse(param.annotation) if param.annotation else None)
    if kinds[0] != kinds[1]:
        return []
    if kinds[0] == "bool":
        return [False, True]
    if kinds[0] == "str":
        values = ["", "a"]
        for node in (before, after):
            for expr in ast.walk(node):
                if isinstance(expr, ast.Compare):
                    for item in (expr.left, *expr.comparators):
                        if (isinstance(item, ast.Constant) and isinstance(item.value, str)
                                and re.fullmatch("[a-zA-Z_-]{1,16}", item.value)):
                            values.append(item.value)
        return list(dict.fromkeys(values))
    if kinds[0] in ("list[int]", "list[float]"):
        n = 1 if kinds[0] == "list[int]" else 1.0
        return [[], [n], [n, n], [-n, n]]
    if kinds[0] not in ("int", "float"):
        return []
    cast = int if kinds[0] == "int" else float
    step = 1 if cast is int else 0.01
    values = []
    for node in (before, after):
        for expr in ast.walk(node):
            if isinstance(expr, ast.Compare):
                for item in (expr.left, *expr.comparators):
                    if isinstance(item, (ast.Constant, ast.UnaryOp)):
                        try:
                            number = ast.literal_eval(item)
                        except ValueError:
                            continue
                        if type(number) in (float, int) and abs(number) <= 10**9 and cast(number) == number:
                            values.extend(map(cast, (number - step, number, number + step)))
    return list(dict.fromkeys(values or list(map(cast, (0, 1, -1)))))


def declarations(source):
    functions = {}
    rebound = set()
    for node in ast.parse(source.decode("utf-8-sig")).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
            functions.setdefault(node.name, []).append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            rebound.update(n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            rebound.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
    return functions, rebound


def inspect_pair(path, sources, trees, selected):
    try:
        root = project_root(trees[0], MANIFESTS | UNSUPPORTED, selected)
    except Gap:
        # Identify candidate declarations only. Preparation must still reject
        # the unresolved layout before either side can execute.
        root = selected or Path(".")
    relative = path.relative_to(root).with_suffix("")
    parts = relative.parts[1:] if relative.parts[0] == "src" else relative.parts
    module = ".".join(parts)
    valid = (parts and module.isascii() and path.name not in ("__init__.py", "conftest.py")
             and not path.stem.endswith("_test") and all(
                 p.isidentifier() and not keyword.iskeyword(p) and p not in ("test", "tests")
                 and not p.startswith("test_") for p in parts))
    candidates = {prefix / filename for prefix in (root, root / "src")
                  for filename in (Path(*parts).with_suffix(".py"), Path(*parts) / "__init__.py")} if parts else set()
    shadowed = any(candidates.intersection(tree.files) != {path} for tree in trees)
    (left, old_names), (right, new_names) = map(declarations, sources)
    for name in sorted(left.keys() | right.keys()):
        old, new = left.get(name, []), right.get(name, [])
        if [ast.dump(n) for n in old] == [ast.dump(n) for n in new]:
            continue
        item = {"target": f"{path}::{name}"}
        if not old or not new:
            item["reason"] = "missing on one side"
        elif len(old) != 1 or len(new) != 1 or name in old_names or name in new_names or shadowed:
            item["reason"] = "ambiguous declaration"
        elif not valid or not name.isascii() or len(name) > 80:
            item["reason"] = "unsupported module or name"
        elif values := inputs(old[0], new[0]):
            if executable_body(old[0]) == executable_body(new[0]) and ast.dump(old[0].args) == ast.dump(new[0].args):
                continue
            item.update(adapter="python", call=[module, name], inputs=values)
        else:
            item["reason"] = "unsupported signature"
        yield item


def forwarding(call, cases, folder):
    module, name = call
    path = folder / "automatic.py"
    path.write_text(f"from {module} import {name} as _target\n\nCASES = {cases!r}\n\n"
                    "def probe(value):\n    return _target(value)\n")
    return {"version": 1, "name": name, "python": {"probe": "./automatic.py", "modules": [module]},
            "max_findings": 40}


def forwarded_call(probe, modules):
    """Recognize only a literal table and a single direct, unmodified call."""
    body = ast.parse(probe.read_bytes()).body
    if len(body) != 3:
        return None
    imported, table, function = body
    if not (isinstance(imported, ast.ImportFrom) and not imported.level and len(imported.names) == 1
            and [imported.module] == modules and isinstance(table, ast.Assign) and len(table.targets) == 1
            and isinstance(table.targets[0], ast.Name) and table.targets[0].id == "CASES"
            and isinstance(function, ast.FunctionDef) and function.name == "probe" and single_argument(function)
            and len(function.body) == 1 and isinstance(function.body[0], ast.Return)):
        return None
    arg, = function.args.posonlyargs + function.args.args
    alias, = imported.names
    name = alias.asname or alias.name
    call = function.body[0].value
    if (arg.annotation or function.returns or function.args.defaults or getattr(function, "type_params", ())
            or name in {"probe", "CASES", arg.arg} or not isinstance(call, ast.Call)
            or not isinstance(call.func, ast.Name) or call.func.id != name
            or len(call.args) != 1 or call.keywords or not isinstance(call.args[0], ast.Name)
            or call.args[0].id != arg.arg):
        return None
    return [imported.module, alias.name]


def validate_probe(source):
    functions, rebound = declarations(source)
    if len(functions.get("probe", [])) != 1 or "probe" in rebound:
        raise ValueError("Expected one unambiguous reviewed probe.")
