"""Shared setup controls for configured Actions runs."""

import hashlib
import os
from pathlib import Path
import subprocess
import time

from . import budget
from .command.process import Unavailable, run
from .git import environment


class Gap(Exception):
    """A fixed diagnostic safe to show without project or installer output."""


def tool(argv, work, extra=None):
    env = {"PATH": os.environ["PATH"], "HOME": str(work), "TMPDIR": str(work),
           "LC_ALL": "C.UTF-8", **(extra or {})}
    try:
        result = run(argv, work, env, 90000, time.monotonic() + budget.remaining(90))
        budget.remaining(1)
    except (Unavailable, budget.Expired):
        raise Gap("Setup tool unavailable or timed out.") from None
    if result.returncode:
        raise Gap("Installation failed. Check public package availability, versions and network.")
    return result.stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Tree:
    """Read committed metadata without following links or applying archive attributes."""

    def __init__(self, revision):
        self.revision = revision
        self.files = {}
        for entry in self.git("ls-tree", "-rzl", revision).split(b"\0"):
            if entry:
                info, name = entry.split(b"\t", 1)
                mode, _, blob, size = info.split()
                self.files[Path(os.fsdecode(name))] = mode, blob, size

    def git(self, *args):
        return subprocess.check_output(["git", *args], env=environment(),
                                       timeout=budget.remaining(15), stderr=subprocess.DEVNULL)

    def read(self, path):
        if path not in self.files:
            raise Gap("Missing committed project file.")
        mode, blob, size = self.files[path]
        if mode not in (b"100644", b"100755") or int(size) > 2**21:
            raise Gap("Expected a regular project file up to 2 MiB.")
        return self.git("cat-file", "blob", blob)


def project_root(tree, names, selected):
    roots = {path.parent for path in tree.files if path.name in names}
    if selected is not None:
        if roots and selected not in roots:
            raise Gap("Reviewed project root has no matching manifest.")
        return selected
    if len(roots) > 1:
        raise Gap("Ambiguous project roots. Select one in the target setup.")
    return next(iter(roots), Path("."))


def runtime_digest(directory):
    """Bind just the runtime inputs. Caches and installer logs never travel."""
    result = hashlib.sha256()
    for name in ("root", "packages", "node_modules"):
        root = directory / name
        for path in [root, *sorted(root.rglob("*"))]:
            if path.is_symlink():
                raise ValueError("Linked dependencies are unsupported.")
            if path.is_file():
                result.update(os.fsencode(path.relative_to(directory)) + b"\0")
                with path.open("rb") as stream:
                    result.update(hashlib.file_digest(stream, "sha256").digest())
    return result.hexdigest()
