"""Shared data checks for the read-only verifier and the standard-library writer."""

from pathlib import Path
import re

from .decision import REFERENCE, selection
from .domain import verified
from .feedback import digest, public
from .publication import decode, encode, read_archive, read_plan, require, same
from .javascript.export import generate as native_draft
from .python.evidence import expectation
from .python.export import adoption_draft


def reviewed(binding, data):
    ref = REFERENCE.fullmatch(binding["reference"])
    require(ref and binding["choice"] in ("base", "head") and digest(data) == ref[5])
    files = read_archive(data)
    index, reports = read_plan(files.copy(), binding["target"], binding["base"], binding["head"],
                               binding["engine"], decision=True)
    i, report, finding = selection(reports, ref[6])
    require(index["plan_sha256"] == binding["plan"] and index["receipt_sha256"][i] == binding["receipt"])
    group = index["plan"]["groups"][i]
    choice = (expectation(report, finding, binding["choice"]) if group["adapter"] == "python"
              else {"finding": finding, "side": binding["choice"]})
    item = choice["finding"]
    # The comment must not hide literals that a test would make public.
    same(public(item["case"]["input"]), item["case"]["input"])
    for side in ("base", "head"):
        value = item[side]["observation"]
        if "returned" in value:
            same(public(value), value)
    require(not re.search(rb"(?i)private|password|secret|token|credential|api_?key", encode(item)))
    return index, files, i, group, choice


def placement(tree, group, choice):
    """Use one established, unambiguous convention in both committed trees."""
    python = group["adapter"] == "python"
    if python:
        module, function = group["call"]
    else:
        definition = group["definition"]
        target = Path(definition["module"])
        require(not target.is_absolute() and ".." not in target.parts and target.suffix in (".js", ".mjs", ".ts")
                and target in tree.files and not set(target.parts) & {"build", "out", "dist", "node_modules"})
        require(re.fullmatch(r"(?:[.]/)?[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*",
                             definition["module"]))
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", choice["finding"]["scenario"]["id"])
                and re.fullmatch(r"[A-Za-z0-9_.-]+", choice["finding"]["case"]["id"]))
        if target.suffix == ".ts":
            config = decode(tree.read(Path("tsconfig.json")))
            options = config["compilerOptions"]
            require(set(config) <= {"compilerOptions", "include", "exclude", "files"}
                    and set(options) <= {"rootDir", "outDir", "target", "module", "noCheck", "strict",
                                         "skipLibCheck", "moduleResolution"}
                    and options["rootDir"] == "." and options["outDir"] == "dist"
                    and options["target"].lower() == options["module"].lower() == "es2022")
            for key in ("include", "exclude", "files"):
                require(all(re.fullmatch(r"[a-zA-Z0-9_*./-]+", value) and not value.startswith("/")
                            and ".." not in Path(value).parts for value in config.get(key, [])))
        module, function = target.stem, definition["export"]
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", module)
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", function))
    stem = f"{module.split('.')[-1]}_{function}_{choice['finding']['evidence_id'][:12]}".lower()
    require(len(stem) <= 160)
    filename = f"test_{stem}.py" if python else f"{stem}.test.mjs"
    suites = set()
    for path, (mode, _, _) in tree.files.items():
        require(not {part.casefold() for part in path.parts} & {
            filename, "test_undertow_regression.py", "regression.test.mjs"})
        if not python:
            require(mode in (b"100644", b"100755") and "node_modules" not in path.parts)
        if path.parts[0].lower() in ("test", "tests"):
            require(path.parts[0] in ("test", "tests") and mode in (b"100644", b"100755"))
        if not python:
            if path.name == "package.json":
                command = decode(tree.read(path)).get("scripts", {}).get("test")
                require(command in (None, "node --test", "tsc && node --test"))
            if path.name.endswith((".test.js", ".test.mjs", ".test.cjs", ".spec.js", ".spec.mjs", ".test.ts")):
                require(path.parent in (Path("test"), Path("tests")) and
                        re.search(rb"""(?:from\s*|require\(\s*)["']node:test["']""", tree.read(path)))
                suites.add(path.parent)
        elif path.suffix == ".py" and (path.name.startswith("test_") or path.name.endswith("_test.py")):
            require(path.parent in (Path("test"), Path("tests")))
            source = tree.read(path)
            require(re.search(rb"(?m)^def test_\w+\(", source) and b"unittest" not in source)
            suites.add(path.parent)
    folder, = suites
    return (folder / filename).as_posix()


def check_proofs(group, choice, proof, data):
    draft = (adoption_draft(group["call"], choice) if group["adapter"] == "python"
             else native_draft(choice, adopt=True)["draft"])
    require(draft["source"].encode() == data and proof["sha256"] == digest(data))
    for kind in ("isolated", "placement"):
        pair = proof[kind]
        require(set(pair) == {"base", "head"} and verified(dict(pair, expectation=choice, draft=draft)))
        for side, record in pair.items():
            fields = {"revision", "evidence_id", "assertion_id", "draft_sha256", "status"}
            if side != choice["side"]:
                fields.add("actual")
            require(set(record) == fields)
