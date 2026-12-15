"""Static Python dependency declarations and isolated wheel installs."""

import json
import os
import re
import platform
import sys
from pathlib import Path
import tomllib

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from undertow.preparation import Gap, digest, project_root, tool


UNSUPPORTED = {"setup.py", "setup.cfg", "Pipfile", "Pipfile.lock", "poetry.lock", "uv.lock",
               "pdm.lock", "environment.yml", "pip.conf"}
MANIFESTS = {"requirements.txt", "pyproject.toml"}


def declarations(data, layout):
    if layout == "requirements":
        lines = (line.split(" #", 1)[0].strip() for line in data.decode().splitlines())
        values = [line for line in lines if line and not line.startswith("#")]
    else:
        doc = tomllib.loads(data.decode())
        project = doc.get("project")
        if (not isinstance(project, dict) or "dependencies" in project.get("dynamic", [])
                or "poetry" in doc.get("tool", {})):
            raise Gap("Expected static project dependencies in pyproject.toml.")
        if not SpecifierSet(project.get("requires-python", "")).contains(platform.python_version()):
            raise Gap("Conflicting Python runtime version.")
        values = project.get("dependencies", [])

    if not isinstance(values, list) or len(values) > 128:
        raise Gap("Expected up to 128 public wheel dependencies.")
    pins = {}
    for line in values:
        if not isinstance(line, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._, <>=!~-]{0,255}", line):
            raise Gap("Unsupported dependency. Use public wheel specifications without credentials.")
        requirement = Requirement(line)
        if layout == "requirements" and not re.fullmatch(r"==[A-Za-z0-9.]+", str(requirement.specifier)):
            raise Gap("Use exact requirements.txt pins.")
        key = canonicalize_name(requirement.name)
        if key in pins and pins[key] != requirement:
            raise Gap("Conflicting dependency versions.")
        pins[key] = requirement
    return [str(pin) for pin in pins.values()]


def detect(tree, config, record, selected, legacy):
    if legacy is not None:
        root = selected or Path(".")
        layout, data = "requirements", legacy
    else:
        root = project_root(tree, MANIFESTS | UNSUPPORTED, selected)
        files = {path.name for path in tree.files if path.parent == root}
        if files & UNSUPPORTED:
            raise Gap("Unsupported Python setup or package manager.")
        if MANIFESTS <= files:
            raise Gap("Conflicting Python manifests. Choose one dependency source.")
        layout, data = "dependency-free", None
        for name in MANIFESTS & files:
            layout = "requirements" if name == "requirements.txt" else "pyproject"
            data = tree.read(root / name)
    record.update(layout=layout, root=str(root))
    for module in config.get("python", {}).get("modules", []):
        relative = Path(*module.split("."))
        if not any(path in tree.files and tree.files[path][0].startswith(b"100")
                   for folder in (root, root / "src")
                   for path in (folder / relative.with_suffix(".py"), folder / relative / "__init__.py")):
            raise Gap("Missing Python module in the selected snapshot root.")
    if data is None:
        return []
    record["manifest_sha256"] = digest(data)
    return declarations(data, layout)


def install(pins, work, record):
    (work / "root").write_text(record["root"])
    packages = work / "packages"
    packages.mkdir()
    if not pins:
        return
    # Resolve in bounded rounds. pip never follows a URL from wheel metadata.
    # Inspect each dependency edge before giving the next set of names to pip.
    resolved = {}
    report = work / "pip.json"
    for _ in range(5):
        tool([sys.executable, "-Im", "pip", "--isolated", "--disable-pip-version-check",
              "install", "--retries", "1", "--timeout", "15", "--quiet", "--no-input", "--no-cache-dir", "--only-binary=:all:",
              "--no-deps", "--no-compile", "--index-url", "https://pypi.org/simple",
              "--target", packages, "--report", report, *pins], work,
             {"PIP_CONFIG_FILE": os.devnull})
        result = json.loads(report.read_bytes())
        record["pip"] = result["pip_version"]
        pending = {}
        for item in result["install"]:
            meta = item["metadata"]
            name, version = canonicalize_name(meta["name"]), meta["version"]
            resolved[name] = version
            record["packages"].append({"name": name, "version": version,
                "sha256": item["download_info"]["archive_info"]["hashes"]["sha256"]})
        for item in result["install"]:
            for entry in item["metadata"].get("requires_dist", []):
                dep = Requirement(entry)
                if dep.marker and not dep.marker.evaluate():
                    continue
                if dep.url or dep.extras:
                    raise Gap("Unsupported transitive dependency source or extras.")
                name = canonicalize_name(dep.name)
                if name in resolved:
                    if resolved[name] not in dep.specifier:
                        raise Gap("Installation failed. Conflicting transitive dependency versions.")
                else:
                    pending[name] = pending.get(name, SpecifierSet()) & dep.specifier
        if not pending:
            return
        if len(pending) + len(resolved) > 128:
            break
        pins = [name + str(spec) for name, spec in pending.items()]
    raise Gap("Dependency graph exceeds the supported size or depth.")
