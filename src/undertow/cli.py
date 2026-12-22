"""Compare trusted Git commits. Review a difference before choosing which behavior to keep."""

import argparse
from importlib.metadata import version
from pathlib import Path
import signal
import subprocess
import sys
import tarfile

from .reports import Once


def parser():
    root = argparse.ArgumentParser(
        prog="undertow", description=__doc__, allow_abbrev=False,
        epilog="Start in your project root with undertow try. Exit 0 for success, 1 for unavailable, "
               "2 for invalid usage and 130 for interruption.")
    root.add_argument("--version", action="version", version=f"undertow {version('undertow')}")
    commands = root.add_subparsers(dest="command", required=True)
    for name, purpose in (
        ("try", "Check your change, committed or not, through your existing Python tests. Needs no setup"),
        ("keep", "Save the old or the new result of a finding from undertow try as a test"),
        ("init", "Suggest an editable scenario without running project code"),
        ("doctor", "Check a reviewed scenario and its prerequisites"),
        ("review", "Compare two commits and save evidence"),
        ("export", "Verify one chosen outcome from saved evidence"),
    ):
        command = commands.add_parser(name, help=purpose, description=purpose, allow_abbrev=False)
        command.register("action", None, Once)
        command.add_argument("--repo", type=Path, help="Project root (default current directory)")
        if name == "keep":
            command.add_argument("side", choices=("old", "new"), help="Result to keep")
            command.add_argument("number", nargs="?", type=int, help="Finding in the last run (default the only one)")
            continue
        if name == "init":
            command.add_argument("--adapter", choices=("python", "javascript"), help="Limit discovery (javascript includes TS)")
            command.add_argument("--target", help="Select one suggested PATH::NAME")
        elif name != "try":
            command.add_argument("--config", type=Path, help="Reviewed file (default REPO/undertow.yml)")
        if name == "export":
            command.add_argument("--evidence", required=True, type=Path, help="Saved review directory")
            command.add_argument("--expect", required=True, choices=("base", "head", "ask"), help="Behavior to keep")
            command.add_argument("--finding", help="Full evidence ID (required for multiple findings unless asking)")
            command.add_argument("--draft-only", action="store_true", help="Generate without verification")
        if name in ("review", "doctor"):
            command.add_argument("--repeats", type=int, help="Batch runs per revision (2–5, default 2)")
            command.add_argument("--max-findings", type=int, help="Confirmed finding limit (1–40, default 1 for Python, 40 otherwise)")
            command.add_argument("--timeout-ms", type=int, help="Non-Python step budget (1–8000 ms, default 2000)")
        if name in ("review", "export"):
            command.add_argument("--output", type=Path, help="New directory (default fresh under REPO/.undertow)")
        command.add_argument("--against", help="Reference ref (default first parent of candidate)"
                             if name != "try" else "Reference ref (default where your branch left the main branch)")
        command.add_argument("--head", help="Candidate ref (default HEAD" + (
            ", with uncommitted work unless --against is given)" if name == "try" else ")"))
    return root


def main():
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    args = parser().parse_args()
    if args.command not in ("try", "keep"):  # These choose their own commits.
        args.head = args.head if args.head is not None else "HEAD"
        args.against = args.against if args.against is not None else args.head + "^"
    try:
        from .onboarding import doctor, initialize, settings, UsageError
    except (ImportError, OSError, ValueError, KeyError):
        print("Missing package dependencies or schema. Reinstall the Undertow wheel.", file=sys.stderr)
        return 1
    try:
        args.repo = (args.repo or Path.cwd()).resolve()
        if args.command == "init":
            return initialize(args)
        if args.command == "try":
            from .trial import run
            return run(args)
        if args.command == "keep":
            from .keep import run
            return run(args)
        if args.config is None and not (args.repo / "undertow.yml").is_file():
            from .onboarding import commits
            commits(args)
        if args.command == "export":
            from .workflow import export
            return export(args)
        overrides = {key: vars(args)[key] for key in ("repeats", "max_findings", "timeout_ms")
                     if vars(args).get(key) is not None}
        config = settings(args, overrides)
        if args.command == "doctor":
            return doctor(args, config)
        from .workflow import review
        return review(args, config, overrides)
    except UsageError as error:
        print(error, file=sys.stderr)
        return 2
    except FileExistsError:
        print("File already exists. Choose a fresh destination.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted. Discard incomplete output.", file=sys.stderr)
        return 130
    except (OSError, subprocess.SubprocessError, tarfile.TarError):
        print("Cannot access project files or snapshots. Check permissions and Git history.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
