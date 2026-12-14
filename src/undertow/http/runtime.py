"""One prepared copy, listener and service per case."""

from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time

from undertow.command.process import program
from undertow.command.runtime import Unavailable, check_paths, environment
from .client import request


def wait_ready(process, port, service, deadline):
    end = min(deadline, time.monotonic() + service.get("startup_ms", 2000) / 1000)
    ready = {"method": "GET", "path": service["ready"]}
    while time.monotonic() < end:
        if process.poll() is not None:
            raise Unavailable("service exited before readiness")
        try:
            if request(port, ready, end)["status"] == 200:
                return
        except TimeoutError:
            break
        time.sleep(0.02)
    if process.poll() is not None:
        raise Unavailable("service exited before readiness")
    raise Unavailable("readiness timeout")


def serve(root, definition, steps, deadline):
    tree = shutil.copytree(Path.cwd(), root / "project", symlinks=True)
    service = definition["http"]
    check_paths(service["start"], tree)
    state = root / "state"
    state.mkdir()
    timeout = definition.get("timeout_ms", 2000) / 1000
    if time.monotonic() >= deadline:
        raise Unavailable("adapter timeout before service launch")
    try:
        listener = socket.socket()
    except OSError:
        raise Unavailable("cannot allocate loopback port") from None
    with listener:
        try:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
        except OSError:
            raise Unavailable("cannot bind loopback port") from None
        fd = listener.fileno()
        env = dict(environment(root, definition), UNDERTOW_FD=str(fd), UNDERTOW_STATE=str(state))
        with program(service["start"], tree, env, stream=subprocess.DEVNULL, pass_fds=(fd,)) as process:
            wait_ready(process, port, service, deadline)
            responses = []
            for index, step in enumerate(steps, 1):
                try:
                    if process.poll() is not None:
                        raise Unavailable("service exited")
                    responses.append(request(port, step, min(deadline, time.monotonic() + timeout)))
                except TimeoutError:
                    raise Unavailable(f"step {index}: request timeout") from None
                except Unavailable as error:
                    raise Unavailable(f"step {index}: {error}") from None
            return {"returned": responses}


def execute(definition, steps, deadline):
    try:
        with tempfile.TemporaryDirectory() as directory:
            return serve(Path(directory), definition, steps, deadline)
    except Unavailable as error:
        return {"unavailable": str(error)}
    except (OSError, ValueError):
        return {"unavailable": "HTTP request failed"}
