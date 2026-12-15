"""Prepare both committed environments for a read-only Actions job."""

import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import tomllib

import yaml

from . import budget
from .command.config import Loader, load
from .git import environment, path_in_snapshot, revisions
from .preparation import Gap, Tree, digest, runtime_digest
from .python import project as python
from .javascript import project as javascript


CALLER = Path(".github/workflows/undertow.yml")
POLICY = Path("undertow-setup.toml")


def local(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[.]/)?[a-zA-Z0-9_][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9_][a-zA-Z0-9_.-]*)*", value):
        raise Gap("Use a repository-relative project path.")
    return Path(value)


def selected_root(target, record):
    selected = None
    if POLICY in target.files:
        data = target.read(POLICY)
        record["policy_sha256"] = digest(data)
        policy = tomllib.loads(data.decode())
        if policy.keys() != {"root"}:
            raise Gap("Unsupported setup policy. Only root is available.")
        selected = Path(".") if policy["root"] == "." else local(policy["root"])
    return selected


def detect(tree, config, record, target, requirements):
    selected = selected_root(target, record)
    if CALLER in target.files or requirements:
        try:
            caller = yaml.load(target.read(CALLER), Loader=Loader)
            reviewed = caller["jobs"]["review"].get("with", {}).get("requirements", "")
        except (yaml.YAMLError, KeyError, AttributeError, TypeError, ValueError, Gap):
            raise Gap("Check the reviewed target caller.") from None
        if requirements != reviewed:
            raise Gap("Changed requirements input. Check the reviewed target caller.")
    legacy = target.read(local(requirements)) if requirements else None
    if "javascript" in config:
        return javascript.install, javascript.detect(tree, config, record, selected)
    if "python" in config or legacy is not None:
        return python.install, python.detect(tree, config, record, selected, legacy)
    record["layout"] = "configured preparation"
    return None, None


def context(head):
    target = Tree(subprocess.check_output(["git", "rev-parse", "HEAD"], env=environment(), text=True).strip())
    base, head = revisions(Path.cwd(), target.revision, head)
    return target, Tree(base), Tree(head)


def reviewed(target):
    scenario = Path("undertow.yml")
    if scenario not in target.files:
        return None
    if target.read(scenario) != path_in_snapshot(Path.cwd(), scenario).read_bytes():
        raise Gap("Check the committed target scenario.")
    config = load(scenario, adapter=None)
    if "python" in config:
        probe = Path(config["python"]["probe"])
        source = target.read(probe)
        if source != path_in_snapshot(Path.cwd(), probe).read_bytes():
            raise Gap("Check the committed target probe.")
        from .python.automatic import validate_probe
        from .python.cli import configured_probe
        validate_probe(source)
        configured_probe(Path.cwd(), config)
    return config


def prepare(work, head, requirements, *, inputs=None, configs=None):
    target, left, right = inputs or context(head)
    configs = configs or [reviewed(target) or {}]
    base, head = left.revision, right.revision
    evidence = {"version": 1, "target": target.revision, "python": platform.python_version()}
    evidence["engine"] = os.getenv("UNDERTOW_ENGINE", "local")
    evidence["platform"] = f"{platform.system()}-{platform.machine()}"

    plans = {}
    for side, revision in (("base", base), ("head", head)):
        start = time.monotonic()
        record = evidence[side] = {"revision": revision, "packages": [], "layout": "unresolved",
                                   "status": "skipped"}
        try:
            budget.remaining(1)
            tree = left if side == "base" else right
            if side == "base":
                policy = tree.files.get(POLICY)
            elif tree.files.get(POLICY) != policy:
                raise Gap("Changed install policy. Review target setup separately.")
            # Check every module path. Within one adapter all targets share
            # the same reviewed project root and manifest pair.
            for config in configs:
                prepared = detect(tree, config, record, target, requirements)
            plans[side] = prepared
        except budget.Expired:
            record.update(status="unavailable", reason="Setup deadline reached.")
        except Gap as error:
            record.update(status="unavailable", reason=str(error))
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
            record.update(status="unavailable", reason="Unsupported or invalid project metadata.")
        record["seconds"] = time.monotonic() - start

    # Finish static checks on both commits before invoking either installer.
    if len(plans) == 2:
        for side, (install, spec) in plans.items():
            start = time.monotonic()
            record = evidence[side]
            directory = work / record["revision"]
            if directory.exists() and base == head:
                evidence[side] = dict(evidence["base"])
                continue
            directory.mkdir()
            try:
                budget.remaining(1)
                if install:
                    install(spec, directory, record)
                record["runtime_sha256"] = runtime_digest(directory)
                budget.remaining(1)
                record["status"] = "ready"
            except budget.Expired:
                record.update(status="unavailable", reason="Setup deadline reached.")
            except Gap as error:
                record.update(status="unavailable", reason=str(error))
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                record.update(status="unavailable", reason="Could not verify installed packages.")
            record["seconds"] += time.monotonic() - start
    return evidence


def save(work, evidence):
    lines = ["### Project setup", "", "Python " + evidence["python"]]
    ready = True
    for side in ("base", "head"):
        record = evidence[side]
        if "root" in record:
            record["root_sha256"] = digest(os.fsencode(record.pop("root")))
        record["seconds"] = round(record["seconds"], 3)
        ready &= record["status"] == "ready"
        lines.append(f"- {side} · `{record['revision']}` · {record['layout']} · "
                     f"{record['status']} in {record['seconds']} s. {record.get('reason', '')}".rstrip())
        if "node" in record:
            lines.append(f"  - Node {record['node']}" +
                         (f" · TypeScript {record['typescript']}" if "typescript" in record else ""))
        packages = record["packages"]
        if packages:
            versions = ", ".join(f"`{item['name']} {item['version']}`" for item in packages[:6])
            lines.append(f"  - {versions}" + (" and others. See environment.json." if len(packages) > 6 else ""))
    for key, label in (("manifest_sha256", "Dependency manifest"), ("lock_sha256", "Lockfile")):
        if (all(evidence[side]["status"] != "skipped" for side in ("base", "head"))
                and evidence["base"].get(key) != evidence["head"].get(key)):
            lines.append(f"\n{label} differs between revisions. Check the environment record.")
    if not ready:
        lines.append("\nComparison unavailable. No application cases ran.")
        if "unfinished" in evidence:
            lines.append(f"{len(evidence['unfinished'])} planned cases remain unfinished.")
    (work / "environment.json").write_text(json.dumps(evidence, indent=2) + "\n")
    (work / "summary.md").write_text("\n".join(lines) + "\n")
    return ready


if __name__ == "__main__":
    work = Path(os.environ["UNDERTOW_SETUP"])
    work.mkdir()
    try:
        result = prepare(work, os.environ["HEAD_SHA"], os.getenv("REQUIREMENTS", ""))
        raise SystemExit(0 if save(work, result) else 1)
    except (Gap, OSError, SyntaxError, ValueError, subprocess.SubprocessError, RecursionError, KeyError):
        print("Review incomplete. Check the target scenario, history and setup.")
        raise SystemExit(1)
