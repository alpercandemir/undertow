"""Prerequisite check shared by the adapter and doctor."""

from pathlib import Path
import shutil
import tempfile

from undertow.command.process import Unavailable, run
from undertow.command.runtime import environment


def check_node(deadline):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        env = environment(root, {})
        if not shutil.which("node", path=env["PATH"]):
            raise Unavailable("Node.js 24 or 26 required on PATH")
        version = run(["node", "--version"], root, env, 2000, deadline)
        if version.returncode or not version.stdout.startswith((b"v24.", b"v26.")):
            raise Unavailable("Node.js 24 or 26 required on PATH")
