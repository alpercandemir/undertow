"""Try inputs close to recorded ones, but only in functions that cannot affect anything else.

Undertow imports this file to check functions and vary inputs. The project's own interpreter runs main(), so the
file imports only the standard library. It never imports the project.
"""

import ast
import builtins
from itertools import zip_longest
import json
import sys

MAX_CONSTANT = 10**7  # A larger one could make a loop or a list exhaust the computer.
MAX_ARGUMENTS = 500  # characters

# Everything below is a list of what is allowed. Anything else, including new syntax, makes a function unsure.
SYNTAX = (
    ast.Return, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.For, ast.While, ast.If, ast.Raise, ast.Assert, ast.Try,
    ast.ExceptHandler, ast.Expr, ast.Pass, ast.Break, ast.Continue,
    ast.BoolOp, ast.NamedExpr, ast.BinOp, ast.UnaryOp, ast.Lambda, ast.IfExp, ast.Dict, ast.Set, ast.ListComp,
    ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Compare, ast.Call, ast.FormattedValue, ast.JoinedStr,
    ast.Constant, ast.Attribute, ast.Subscript, ast.Starred, ast.Name, ast.List, ast.Tuple, ast.Slice,
    ast.comprehension, ast.arguments, ast.arg, ast.keyword,
    ast.expr_context, ast.boolop, ast.operator, ast.unaryop, ast.cmpop,
)
BUILTINS = {name: getattr(builtins, name) for name in (
    "abs all any bin bool bytes chr dict divmod enumerate filter float format frozenset hex int isinstance len list "
    "map max min oct ord pow range repr reversed round set sorted str sum tuple zip").split()}
BUILTINS |= {name: value for name, value in vars(builtins).items()
             if isinstance(value, type) and issubclass(value, Exception)}
VALUES = (str, bytes, int, float, list, tuple, dict, set, frozenset)
METHODS = {name for kind in VALUES for name in dir(kind) if not name.startswith("_")} | {"__getitem__"}
CHANGES = set("add append clear difference_update discard extend insert intersection_update pop popitem remove reverse "
              "setdefault sort symmetric_difference_update update".split())
FRESH = ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp
FRESH_CALLS = {"dict", "list", "set", "sorted"}


class Unsure(ValueError):
    """Undertow cannot show that a function has no side effects."""


def immutable(node):
    try:
        hash(ast.literal_eval(node))
    except (ValueError, TypeError):
        return False
    return True


def bindings(tree):
    """Map each module-level name to everything that could set it."""
    found = {}

    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(name := getattr(child, "name", None), str):
                found.setdefault(name, []).append(child)
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                for alias in child.names:
                    found.setdefault((alias.asname or alias.name).split(".")[0], []).append(child)
            elif isinstance(child, ast.Name) and not isinstance(child.ctx, ast.Load):
                # Keep the statement for a plain assignment, which may hold a constant.
                plain = isinstance(node, ast.AnnAssign) or isinstance(node, ast.Assign) and len(node.targets) == 1
                found.setdefault(child.id, []).append(node if plain else child)
            elif not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                visit(child)

    visit(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Global):
            for name in node.names:
                found.setdefault(name, []).append(node)
    return found


def fresh(nodes):
    """Name variables that only ever hold a container this function built. Changing one affects nobody else."""
    stores = [node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)]
    built = [target.id for node in nodes if isinstance(node, (ast.Assign, ast.AnnAssign))
             for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
             if isinstance(target, ast.Name) and (isinstance(node.value, FRESH) or isinstance(node.value, ast.Call)
                                                  and isinstance(node.value.func, ast.Name)
                                                  and node.value.func.id in FRESH_CALLS)]
    return {name for name in built if built.count(name) == stores.count(name)}


def check(function):
    """Return the outside names a function uses. Raise Unsure at anything that is not plain computation."""
    if type(function) is not ast.FunctionDef or function.decorator_list or getattr(function, "type_params", None):
        raise Unsure("is not a plain function")
    if not all(map(immutable, filter(None, function.args.defaults + function.args.kw_defaults))):
        raise Unsure("has a default value that is not a constant")
    # Annotations and docstrings can name anything and do not affect the result.
    function.returns = None
    for node in ast.walk(function):
        if isinstance(node, (ast.arg, ast.AnnAssign)):
            node.annotation = ast.Constant(None) if isinstance(node, ast.AnnAssign) else None
    if ast.get_docstring(function, clean=False) is not None:
        function.body = function.body[1:] or [ast.Pass()]

    nodes = [node for statement in function.body for node in ast.walk(statement)]
    for node in nodes:
        if not isinstance(node, SYNTAX):
            raise Unsure(f"uses {type(node).__name__}")
    parameters = {node.arg for node in ast.walk(function) if isinstance(node, ast.arg)}
    own = fresh(nodes) - parameters
    local = parameters | {node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    local |= {node.name for node in nodes if isinstance(node, ast.ExceptHandler) and node.name}

    def owned(node):
        return isinstance(node, ast.Name) and node.id in own

    for node in nodes:
        if isinstance(node, ast.Attribute):
            if not isinstance(node.ctx, ast.Load):
                raise Unsure(f"sets the attribute {node.attr}")
            if node.attr not in METHODS or node.attr in CHANGES and not owned(node.value):
                raise Unsure(f"uses the attribute {node.attr}")
        elif isinstance(node, ast.Subscript) and not isinstance(node.ctx, ast.Load) and not owned(node.value):
            raise Unsure("changes a container it did not create")
        elif isinstance(node, ast.Call) and not isinstance(node.func, ast.Attribute):
            if not isinstance(node.func, ast.Name) or node.func.id in local:
                raise Unsure("calls a function that is only known when it runs")
    return [node.id for node in nodes if isinstance(node, ast.Name) and node.id not in local]


def extract(tree, name):
    """Return standalone source for one function with the helpers and constants it uses, or raise Unsure."""
    bound, parts = bindings(tree), {}
    if name not in bound:
        raise Unsure("is a method" if "." in name else "is not a plain function")
    if "*" in bound:
        raise Unsure("is in a module with a star import")

    def include(name):
        if name in parts or name not in bound and name in BUILTINS:
            return
        node = bound[name][0] if len(bound.get(name, ())) == 1 else None
        parts[name] = ""  # A function may call itself.
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value and immutable(node.value):
            parts[name] = f"{name} = {ast.unparse(node.value)}"
        elif isinstance(node, ast.FunctionDef):
            for used in check(node):
                include(used)
            parts[name] = ast.unparse(node)
        else:
            raise Unsure(f"uses {name}")

    if not isinstance(bound[name][0], ast.FunctionDef):
        raise Unsure("is not a plain function")
    include(name)
    return "\n".join(parts.values())


def parse(text):
    """Read recorded arguments back as values. Return None unless all of them are literals."""
    try:
        call = ast.parse(f"_({text})", mode="eval").body
        if (len(text) > MAX_ARGUMENTS or not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name)
                or any(item.arg is None for item in call.keywords)):
            return None
        return ([ast.literal_eval(item) for item in call.args],
                {item.arg: ast.literal_eval(item.value) for item in call.keywords})
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def constants(sources):
    """Collect the numbers and strings in the code. Conditions usually change at one of them."""
    found = {}
    for source in sources:
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Constant, ast.UnaryOp)) and immutable(node):
                value = ast.literal_eval(node)
                if type(value) is str or type(value) in (int, float) and abs(value) <= MAX_CONSTANT:
                    found[type(value), value] = value
    return list(found.values())


def variants(value, known):
    """Yield copies of a value with one number or string replaced."""
    kind = type(value)
    if kind in (int, float):
        yield from (value + 1, value - 1)
        yield from (kind(item) for item in known if type(item) in {int, kind})
    elif kind is str:
        yield from (item for item in known if type(item) is str)
    elif kind in (list, tuple):
        for index, item in enumerate(value):
            for other in variants(item, known):
                yield kind([*value[:index], other, *value[index + 1:]])
    elif kind is dict:
        for key, item in value.items():
            for other in variants(item, known):
                yield {**value, key: other}


def vary(recorded, known):
    """Yield (new arguments, the recorded ones they came from), taking turns between recorded calls."""
    def changes(text):
        positional, named = parse(text)
        for values in variants([*positional, *named.values()], known):
            parts = map(repr, values[:len(positional)])
            pairs = zip(named, values[len(positional):])
            yield ", ".join([*parts, *(f"{name}={value!r}" for name, value in pairs)]), text

    for turn in zip_longest(*map(changes, recorded)):
        yield from filter(None, turn)


def main():
    from recorder import Describe
    request, describe, outcomes = json.load(sys.stdin), Describe([]), []
    code = compile(request["source"], "<extracted>", "exec")
    for text in request["inputs"]:
        # Each call starts from nothing: no module, no import system and no result of an earlier call.
        names = {"__builtins__": BUILTINS}
        exec(code, names)
        positional, named = parse(text)
        try:
            outcomes.append(describe(names[request["name"]](*positional, **named)))
        except Exception as error:
            outcomes.append(f"raises {type(error).__name__}")
    json.dump(outcomes, sys.stdout)


if __name__ == "__main__":
    main()
