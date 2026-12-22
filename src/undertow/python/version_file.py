"""Share the version file that a build writes and no commit contains, so that both versions can be imported."""

from pathlib import Path
import tomllib

from ..git import path_in_snapshot


def table(value, *keys):
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, dict) else {}


def declared(tree):
    """Read which Python files hatch-vcs or setuptools-scm write when they build this commit."""
    try:
        tool = table(tomllib.loads((tree / "pyproject.toml").read_text(encoding="utf-8")), "tool")
    except (OSError, ValueError, RecursionError):
        return set()
    hatch, scm = table(tool, "hatch", "build"), table(tool, "setuptools_scm")
    names = [table(scope, "hooks", "vcs").get("version-file") for scope in (hatch, *table(hatch, "targets").values())]
    paths = {Path(name) for name in (*names, scm.get("version_file"), scm.get("write_to")) if isinstance(name, str)}
    return {path for path in paths if path.suffix == ".py" and not path.is_absolute() and ".." not in path.parts}


def share(repo, trees):
    """Copy the user's version file into the trees that lack it. Return the shared and the missing paths.

    Every tree must end up with the same bytes, so the file cannot cause a difference. If a commit contains
    another version of it, nothing is copied.
    """
    shared, missing = [], []
    for path in sorted(set().union(*map(declared, trees))):
        try:
            targets = [path_in_snapshot(tree, path) for tree in trees]
            targets = [target for target in targets if target.parent.is_dir()]
            committed = {target.read_bytes() for target in targets if target.exists()}
            lacking = [target for target in targets if not target.exists()]
            source = path_in_snapshot(repo, path)
        except ValueError:
            continue  # A symbolic link could lead out of the project.
        if lacking and source.is_file():
            content = source.read_bytes()
            if committed <= {content}:
                for target in lacking:
                    target.write_bytes(content)
                shared.append(path.as_posix())
        elif lacking and not committed:
            missing.append(path.as_posix())
    return shared, missing
