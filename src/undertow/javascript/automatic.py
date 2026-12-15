"""Run the locked parser on bounded declaration pairs outside the checkout."""

import json
from pathlib import Path
import tempfile
import time

from .. import budget
from ..command.config import validate
from ..command.process import run, Unavailable
from ..command.runtime import environment
from ..preparation import Gap, digest
from .runtime import check_node

SUFFIXES = {".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx", ".mts", ".cts"}


def exclusion(path, trees):
    if path.suffix not in (".js", ".ts", ".mjs") or path.name.endswith(".d.ts"):
        return "unsupported source format"
    if any(p.startswith(".") or p.lower() in {"node_modules", "dist", "build", "out"} for p in path.parts):
        return "excluded directory"
    if path.suffix == ".js" and any(path.with_suffix(".ts") in tree.files for tree in trees):
        return "possible stale build"


def inspect_pairs(pairs):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source, out = root / "pairs.json", root / "targets.json"
        source.write_text(json.dumps(pairs))
        deadline = time.monotonic() + budget.remaining(8)
        try:
            check_node(deadline)
            result = run(["node", Path(__file__).with_suffix(".mjs"), source, out],
                         root, environment(root, {}), 8000, deadline)
        except Unavailable:
            raise Gap("Native discovery unavailable.") from None
        if result.returncode or not out.is_file():
            raise Gap("Native discovery unavailable.")
        data = json.loads(out.read_bytes())
    for item in data["targets"]:
        if "call" in item:
            try:
                configuration(item["call"], {"sample": []})
            except ValueError:
                item["reason"] = "unsupported module or export name"
    parser = {"node": data["node"], "typescript": data["typescript"],
              "compiler_lock_sha256": digest(Path(__file__).with_name("package-lock.json").read_bytes())}
    return data["targets"], data["excluded"], parser


def configuration(call, cases):
    config = {"version": 1, "name": call["export"], "javascript": call, "cases": cases}
    validate(config, adapter="javascript")
    return config
