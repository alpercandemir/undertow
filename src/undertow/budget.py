"""One monotonic clock per invocation. Local adapter calls keep their own limits."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import os
import time


@dataclass
class Clock:
    start: float
    end: float
    wall_start: float
    first_comparable: float | None = None

    def elapsed(self):
        return round(time.monotonic() - self.start, 4)


_active = ContextVar("invocation", default=None)


@contextmanager
def invocation(seconds=480, *, started=None):
    now = time.monotonic()
    if started is None:
        started = os.getenv("UNDERTOW_STARTED")
    wall = time.time()
    age = wall - int(started) if started is not None else 0
    if age < 0:
        raise ValueError("Invalid invocation start")
    end = now + seconds - age
    if job := os.getenv("UNDERTOW_JOB_STARTED"):
        job_age = wall - int(job)
        if job_age < 0:
            raise ValueError("Invalid job start")
        end = min(end, now + 210 - job_age)
    clock = Clock(now, end, wall)
    token = _active.set(clock)
    try:
        yield clock
    finally:
        _active.reset(token)


def comparable():
    clock = _active.get()
    if clock and clock.first_comparable is None:
        clock.first_comparable = clock.elapsed()


class Expired(RuntimeError):
    pass


def remaining(limit, *, reserve=0):
    clock = _active.get()
    if clock:
        limit = min(limit, clock.end - time.monotonic() - reserve)
    if limit <= 0:
        raise Expired("Invocation deadline reached")
    return limit


@contextmanager
def phase(seconds):
    clock = _active.get()
    if not clock:
        yield
        return
    end = clock.end
    clock.end = min(end, time.monotonic() + seconds)
    try:
        yield
    finally:
        clock.end = end
