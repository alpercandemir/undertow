"""Bound both pipes while the program and its children are running."""

from contextlib import contextmanager, suppress
import os
from selectors import DefaultSelector, EVENT_READ
import signal
import subprocess
import time

OUTPUT_LIMIT = 64 * 1024


class Unavailable(Exception):
    """No application observation was established."""


@contextmanager
def program(argv, cwd, env, *, stream=subprocess.PIPE, pass_fds=()):
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, process_group=0,
                                   stdout=stream, stderr=stream, pass_fds=pass_fds)
    except OSError:
        raise Unavailable("executable missing or could not start") from None
    with process:
        try:
            yield process
        finally:
            # Descendants can close the pipes and outlive a successful parent.
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)


def run(argv, cwd, env, timeout_ms, deadline):
    end = min(deadline, time.monotonic() + timeout_ms / 1000)
    if end <= time.monotonic():
        raise Unavailable("adapter timeout before launch")
    stdout, stderr = bytearray(), bytearray()
    with program(argv, cwd, env) as process, DefaultSelector() as pipes:
        try:
            pipes.register(process.stdout, EVENT_READ, stdout)
            pipes.register(process.stderr, EVENT_READ, stderr)
            while pipes.get_map():
                remaining = end - time.monotonic()
                if remaining <= 0:
                    raise Unavailable("program timeout")
                for key, _ in pipes.select(remaining):
                    chunk = os.read(key.fd, 8192)
                    if not chunk:
                        pipes.unregister(key.fd)
                    elif len(stdout) + len(stderr) + len(chunk) > OUTPUT_LIMIT:
                        raise Unavailable("combined output limit exceeded (64 KiB)")
                    else:
                        key.data.extend(chunk)
            status = process.wait(timeout=max(0, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise Unavailable("program timeout") from None
    if status < 0:
        raise Unavailable(f"program terminated by signal {-status}")
    return subprocess.CompletedProcess(argv, status, bytes(stdout), bytes(stderr))
