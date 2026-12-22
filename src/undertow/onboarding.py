"""Suggest and check one reviewed configuration from the project root."""

from pathlib import Path
import shutil
import subprocess

import yaml

from .command import cli as command
from .command.config import load, validate
from .git import check_snapshot_support, environment, modified_paths, revisions, snapshots
from .javascript.cli import configuration, diagnose, discover
from .python import cli as python
from .python.discovery import suggestions


def initialize(args):
    path = args.repo / "undertow.yml"
    if path.exists() or path.is_symlink():
        print("Existing undertow.yml preserved. Inspect it and run undertow doctor.")
        return 0
    base, head = commits(args)
    changed = modified_paths(args.repo, base, head)
    with snapshots(args.repo, base, head) as trees:
        options = [] if args.adapter == "javascript" else list(suggestions(changed, trees))
        native = any(path.endswith((b".js", b".mjs", b".ts")) for path in changed.split(b"\0"))
        if args.adapter == "javascript" or (native and args.adapter != "python"):
            try:
                diagnose(needs_compiler=True)
            except ValueError as error:
                raise ValueError(f"{error} For Python only, use undertow init --adapter python.") from None
            plans, _ = discover(trees)
            for plan in plans:
                config = configuration(plan)
                label = config["javascript"]["module"][2:] + "::" + config["name"]
                options.append((label, config, None))
    matches = [item for item in options if args.target is None or item[0] == args.target]
    if len(matches) != 1:
        if options:
            print("Choose a changed declaration with undertow init --target PATH::NAME")
            print(*(item[0] for item in options), sep="\n")
        else:
            print("No supported change found. Supply a reviewed command, http, javascript or python scenario in undertow.yml.")
        return 1
    label, config, source = matches[0]
    validate(config, adapter=None)
    if source:
        with (args.repo / config["python"]["probe"]).open("x", encoding="utf-8") as probe:
            probe.write(source)
    with path.open("x", encoding="utf-8") as stream:
        yaml.safe_dump(config, stream, sort_keys=False)
    print(f"Selected {label} because its supported declaration changed between commits.")
    files = "undertow.yml and undertow_probe.py" if source else "undertow.yml"
    print(f"Review the sample inputs in {files}, then run undertow doctor.")
    return 0


class UsageError(ValueError):
    """Correct a setting or argument and retry."""


def settings(args, overrides):
    path = args.config or args.repo / "undertow.yml"
    if not path.is_file():
        raise UsageError("Missing configuration. Run undertow init or specify --config.")
    try:
        config = load(path, adapter=None, **overrides)
    except ValueError as error:
        raise UsageError(f"{error}. Check version 1, adapter settings and cases against the schema.") from None
    except (OSError, RecursionError):
        raise UsageError("Cannot read configuration. Check file permissions and nesting.") from None
    return config


def commits(args, warn=True):
    if not shutil.which("git"):
        raise ValueError("Install Git and make git available on PATH.")
    state = subprocess.run(["git", "-C", args.repo, "status", "--porcelain"], timeout=15,
                           env=environment(), capture_output=True)
    if state.returncode:
        raise ValueError("Use a Git working tree. Set --repo to its project root.")
    if state.stdout and warn:
        print("Git working tree has uncommitted files. Only committed sources are compared.")
    if not shutil.which("cp"):
        raise ValueError("Install cp on PATH to copy snapshots.")
    try:
        base, head = revisions(args.repo, args.against, args.head)
    except ValueError:
        raise ValueError("Check --against and --head and fetch full Git history. Require exactly one merge base.") from None
    print(f"Git merge base {base} → head {head}")
    return base, head


def doctor(args, config):
    check_snapshot_support()
    commits(args)
    kind = next(name for name in ("command", "http", "javascript", "python") if name in config)
    print(f"Valid {kind} configuration v1.")
    if not (Path(__file__).parent / kind / "worker.py").is_file():
        raise ValueError("Missing adapter worker. Reinstall the Undertow wheel.")
    if kind == "javascript":
        diagnose(needs_compiler=config[kind]["module"].endswith(".ts"))
    elif kind == "python":
        try:
            python.diagnose(args.repo, config)
        except (SyntaxError, ValueError, OSError):
            raise UsageError("Check the Python probe path, syntax, modules and cases.") from None
    else:
        command.diagnose(config)
    print("Check project dependencies on both commits. Doctor does not run project code.")
    return 0
