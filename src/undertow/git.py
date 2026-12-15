"""Resolve committed revisions and manage pristine snapshots."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from . import budget

SHA = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def environment():
    # A local refs/replace entry can substitute different bytes under the recorded SHA.
    return {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1"}


def revisions(repo, against, head):
    git = ["git", "-C", repo]

    def commit(ref):
        result = subprocess.run([*git, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
                                env=environment(), text=True, capture_output=True, timeout=budget.remaining(15))
        sha = result.stdout.strip()
        if result.returncode or not SHA.fullmatch(sha):
            raise ValueError(f"Cannot resolve {ref!r} to a local commit.")
        return sha

    candidate = commit(head)
    result = subprocess.run([*git, "merge-base", "--all", commit(against), candidate],
                            env=environment(), text=True, capture_output=True, timeout=budget.remaining(15))
    bases = result.stdout.splitlines()
    if result.returncode or len(bases) != 1:
        raise ValueError("Expected one merge base. Check both refs and fetch their full history.")
    return bases[0], candidate


def path_in_snapshot(root, relative):
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("The selected test path traverses a symbolic link.")
    if path.exists() and not path.is_file():
        raise ValueError("The selected test path must be a regular file.")
    return path


def check_snapshot_support():
    if not hasattr(tarfile, "data_filter"):
        raise ValueError("Install a current Python 3.11+ with tarfile.data_filter for safe snapshot extraction.")


def git_snapshot(repo, revision, directory, env):
    check_snapshot_support()
    directory.mkdir()
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", f"{revision}^{{commit}}"],
                       env=env, stdout=archive, stderr=subprocess.PIPE, check=True, timeout=budget.remaining(60))
        archive.seek(0)
        with tarfile.open(fileobj=archive) as tree:
            # Git records the peeled commit in the global tar header, even for a tag.
            if tree.pax_headers.get("comment") != revision:
                raise ValueError("The archive does not match the requested commit. Use its full commit SHA.")
            def checked(member, path):
                budget.remaining(1)
                return tarfile.data_filter(member, path)

            tree.extractall(directory, filter=checked)


@dataclass(frozen=True)
class Snapshot:
    revision: str
    path: Path


@contextmanager
def snapshots(repo, base, head):
    with tempfile.TemporaryDirectory() as directory:
        trees = {}
        for side, revision in (("base", base), ("head", head)):
            if not SHA.fullmatch(revision):
                raise ValueError("Use full Git commit SHAs.")
            path = Path(directory) / side
            git_snapshot(repo, revision, path, environment())
            trees[side] = Snapshot(revision, path)
        yield trees


def modified_paths(repo, base, head):
    return subprocess.check_output(
        ["git", "-C", str(repo), "diff", "--no-renames", "--name-only", "--diff-filter=M",
         "-z", base, head, "--"], env=environment(), timeout=10,
    )
