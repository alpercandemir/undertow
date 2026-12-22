"""Resolve committed revisions and manage pristine snapshots."""

from contextlib import contextmanager
from dataclasses import dataclass
import glob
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
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_OPTIONAL_LOCKS": "0"}  # git status would otherwise refresh the user's index.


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


def uncommitted(repo):
    """Commit the working tree without touching the user's files, index, stash or refs. Return None if it is clean."""
    # Git must read the user's own configuration here, or globally ignored files would be included.
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_") or name.startswith("GIT_CONFIG")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    # Saved reports, bytecode and virtual environments are not part of a change, even when nothing ignores them.
    generated = [".undertow", *(path.parent.name for path in repo.glob("*/pyvenv.cfg"))]
    # git add refuses to exclude an already ignored path by its literal name, so write its first letter as a pattern.
    generated = [f"[{name[0]}]{glob.escape(name[1:])}" for name in generated]
    paths = ["--", ".", *(f":(exclude,glob){pattern}" for name in generated for pattern in (name, f"{name}/**")),
             ":(exclude,glob)**/__pycache__/**"]

    def git(*arguments):
        result = subprocess.run(["git", "-C", repo, "-c", f"core.hooksPath={os.devnull}", *arguments], env=env,
                                text=True, errors="replace", capture_output=True, timeout=budget.remaining(60))
        if result.returncode:
            lines = result.stderr.strip().splitlines() or ["git failed"]
            reason = next((line for line in lines if line.startswith(("error:", "fatal:"))), lines[0])
            raise ValueError(f"Cannot include your uncommitted work. Git reports {reason}")
        return result.stdout.strip()

    try:
        head = git("rev-parse", "--verify", "HEAD^{commit}")
    except ValueError:
        return None  # The caller explains a missing repository or first commit.
    if not git("status", "--porcelain", "--untracked-files=all", *paths):
        return None
    with tempfile.TemporaryDirectory() as directory:
        env["GIT_INDEX_FILE"] = str(Path(directory) / "index")
        git("read-tree", "HEAD")
        git("add", "--all", *paths)
        tree = git("write-tree")
    if tree == git("rev-parse", "HEAD^{tree}"):
        return None
    # A fixed author and the parent's date give the same work on the same commit the same ID.
    date = git("show", "--no-patch", "--no-show-signature", "--format=%ct +0000", head)
    for role in ("AUTHOR", "COMMITTER"):
        env.update({f"GIT_{role}_NAME": "Undertow", f"GIT_{role}_EMAIL": "undertow@example.invalid",
                    f"GIT_{role}_DATE": date})
    return git("commit-tree", tree, "-p", head, "-m", "Uncommitted work compared by undertow try")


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
