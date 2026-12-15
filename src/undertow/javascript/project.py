"""Detect registry-only npm projects without running package scripts."""

import json
from pathlib import Path
import re

from undertow.preparation import Gap, digest, project_root, tool
from undertow.protocol import unique_object

PAIR = {"package.json", "package-lock.json"}
OTHER = {"yarn.lock", "pnpm-lock.yaml", "npm-shrinkwrap.json", "bun.lock", "bun.lockb", ".npmrc"}
NAME = r"(?:@[a-z0-9_-][a-z0-9_.-]*/)?[a-z0-9_-][a-z0-9_.-]*"
FIELDS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")


def dependencies(package):
    if package.get("optionalDependencies") or package.get("optional"):
        raise Gap("Unsupported npm optional dependency.")
    if package.keys() & {"workspaces", "overrides", "link", "hasInstallScript",
                         "bundledDependencies", "bundleDependencies", "inBundle"}:
        raise Gap("Unsupported npm workspace, link, override or install hook.")
    for key in FIELDS:
        for name, spec in package.get(key, {}).items():
            if not re.fullmatch(NAME, name) or not re.fullmatch(r"[0-9v.x* ~^<>=|+-]+", spec):
                raise Gap("Expected public npm version specifications.")


def validate(manifest, lock):
    if lock.get("lockfileVersion") != 3 or "dependencies" in lock:
        raise Gap("Use an npm v3 lockfile.")
    packages = lock["packages"]
    if len(packages) > 129:
        raise Gap("Expected up to 128 locked packages.")
    root = packages[""]
    dependencies(manifest)
    dependencies(root)
    if any(manifest.get(key) != root.get(key) for key in (*FIELDS, "name", "version")):
        raise Gap("Conflicting package.json and lockfile. Refresh both together.")
    for field in ("dependencies", "devDependencies"):
        if any(f"node_modules/{name}" not in packages for name in manifest.get(field, {})):
            raise Gap("Incomplete npm lock. Refresh both files together.")
    entries = {}
    for path, package in packages.items():
        if not path:
            continue
        dependencies(package)
        if not re.fullmatch(rf"node_modules/{NAME}(?:/node_modules/{NAME})*", path):
            raise Gap("Unsupported npm package path.")
        name = path.rsplit("node_modules/", 1)[1]
        version = package["version"]
        url = f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz"
        if (not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+(?:-[a-zA-Z0-9.-]+)?", version)
                or package.get("resolved") != url or package.get("name", name) != name
                or not re.fullmatch(r"sha512-[a-zA-Z0-9+/]{86}==", package.get("integrity", ""))):
            raise Gap("Expected public npm tarballs with SHA-512 integrity.")
        entries[path] = {"name": name, "version": version, "integrity": package["integrity"]}
    return entries


def detect(tree, config, record, selected):
    root = project_root(tree, PAIR | OTHER, selected)
    module = Path(config["javascript"]["module"])
    record.update(root=str(root), language="typescript" if module.suffix == ".ts" else "javascript")
    if (not module.is_relative_to(root) or module not in tree.files
            or not tree.files[module][0].startswith(b"100")):
        raise Gap("Missing JavaScript or TypeScript source in the selected root.")
    files = {path.name for path in tree.files if path.parent == root}
    if files & OTHER:
        raise Gap("Unsupported npm policy or package manager.")
    if not files & PAIR:
        record["layout"] = "dependency-free"
        return None
    if not PAIR <= files:
        raise Gap("Expected both package.json and package-lock.json.")
    data = {name: tree.read(root / name) for name in PAIR}
    record.update(layout="npm", manifest_sha256=digest(data["package.json"]),
                  lock_sha256=digest(data["package-lock.json"]))
    manifest, lock = (json.loads(data[key].decode(), object_pairs_hook=unique_object)
                      for key in ("package.json", "package-lock.json"))
    return data, validate(manifest, lock)


def install(spec, work, record):
    version = tool(["node", "--version"], work).decode().strip()
    if not re.fullmatch(r"v(?:24|26)\.\d+\.\d+", version):
        raise Gap("Node.js 24 or 26 required.")
    record["node"] = version
    if record["language"] == "typescript":
        here = Path(__file__).parent
        compiler = here / "node_modules/typescript/package.json"
        if not compiler.is_file() or json.loads(compiler.read_bytes())["version"] != "5.9.3":
            raise Gap("Locked TypeScript 5.9.3 unavailable.")
        record.update(typescript="5.9.3", compiler_lock_sha256=digest((here / "package-lock.json").read_bytes()))
    if spec is None:
        (work / "node_modules").mkdir()
        return
    data, entries = spec
    for name, blob in data.items():
        (work / name).write_bytes(blob)
    record["npm"] = tool(["npm", "--version"], work).decode().strip()
    tool(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--no-bin-links",
          "--fetch-retries=1", "--fetch-timeout=15000", "--engine-strict", "--registry=https://registry.npmjs.org/", "--cache", work / "cache"], work)
    (work / "node_modules").mkdir(exist_ok=True)
    for path, expected in entries.items():
        installed = json.loads((work / path / "package.json").read_bytes())
        if any(installed.get(key) != expected[key] for key in ("name", "version")):
            raise Gap("Installed npm package differs from the lockfile.")
    record["packages"] = list(entries.values())
