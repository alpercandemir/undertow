"""Run a project's tests and record what they receive back from its code.

This file runs under the project's own interpreter, so it imports only pytest and the standard library.
"""

import contextlib
import inspect
import json
from pathlib import Path
import random
import re
import socket
import sys
import threading
import types
import weakref

TOOL = 4
NO_PYTEST = 78  # exit status, distinct from Python's own 1 and 2
MAX_TEXT = 20_000
MAX_NODES, MAX_DEPTH = 10_000, 20  # items in one value, and how deep they are nested
# Objects without a repr often refer to each other, so each one uses up more of both limits.
OBJECT_NODES, OBJECT_DEPTH = 25, 4
MAX_CALLS = 400  # per function, test and kind of thread
GENERATOR, COROUTINE, ASYNC_GENERATOR = 0x20, 0x80, 0x200
VARARGS, VARKEYWORDS = 0x04, 0x08
NAMED = (type, types.ModuleType, types.FunctionType, types.MethodType, types.BuiltinFunctionType)
# Tests call these through assertions, so their results repeat what the test expected.
COMPARISONS = {"__eq__", "__ne__", "__hash__"}
ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")
RANDOM_NAME = re.compile(r"(<tmp>/tmp)[a-z0-9_]{8}\b")
NEW_SOCKET = socket.socket.__init__.__code__
THREADING = threading.Thread.run.__code__.co_filename
# Python places small objects in blocks of 16 to 512 bytes. A bytearray needs one byte more than its size.
BLOCKS = range(15, 512, 16)
PORT = re.compile(r"(?<![\w.])\d{4,5}(?!\w|\.\d)")


def is_test(relative):
    """Name test files the way pytest projects do. Everything else is the code under review."""
    path = Path(relative)
    return (bool({"test", "tests"}.intersection(path.parts[:-1])) or path.name == "conftest.py"
            or path.stem.startswith("test_") or path.stem.endswith("_test"))


def public_state(value):
    """Read stored public attributes. Bypass __getattr__ and properties, which can run project code."""
    names = {name for kind in type(value).__mro__ for name, item in vars(kind).items()
             if isinstance(item, types.MemberDescriptorType)}
    with contextlib.suppress(AttributeError):
        names.update(object.__getattribute__(value, "__dict__"))
    for name in sorted(names):
        if not name.startswith("_"):
            with contextlib.suppress(AttributeError):
                yield name, object.__getattribute__(value, name)


class Describe:
    """Write a value as text. Keep type distinctions and leave out private state, addresses and picked ports."""

    def __init__(self, places, ports=()):
        self.places = places
        self.ports = ports

    def __call__(self, value):
        self.nodes, self.cut = 0, False
        try:
            text = self.clean(self.text(value, 0))
        except Exception as error:
            # An observer must never raise inside the project's own call.
            return f"<unreadable: {type(error).__name__}>"
        if len(text) <= MAX_TEXT:
            return text
        self.cut = True
        return text[:MAX_TEXT] + "…"

    def clean(self, text):
        """Leave out what differs between two runs of the same code."""
        text = ADDRESS.sub("", text)
        for path, label in self.places:
            text = text.replace(path, label)
        text = RANDOM_NAME.sub(r"\1", text)
        if self.ports:
            text = PORT.sub(lambda found: "<port>" if int(found[0]) in self.ports else found[0], text)
        return text

    def text(self, value, depth):
        self.nodes += 1
        if self.nodes > MAX_NODES or depth > MAX_DEPTH:
            self.cut = True
            return "…"
        kind = type(value)
        try:
            if kind in (list, tuple, set, frozenset, dict):
                return self.container(value, kind, depth)
            if issubclass(kind, NAMED):
                return getattr(value, "__qualname__", None) or value.__name__
            if kind in (str, bytes, bytearray):
                return self.string(value)
            if kind.__repr__ is not object.__repr__:
                return repr(value)
            self.nodes += OBJECT_NODES - 1
            fields = ", ".join(f"{name}={self.text(item, depth + OBJECT_DEPTH)}"
                               for name, item in public_state(value))
            return f"{kind.__qualname__}({fields})"
        except Exception as error:
            return f"<{kind.__qualname__}, unreadable: {type(error).__name__}>"

    def string(self, value):
        """Write a long value only as far as the report shows it. As text, bytes can take four times their size."""
        quotes = ("'", '"') if type(value) is str else (b"'", b'"')
        size = 2 * MAX_TEXT
        while size < len(value):
            # repr() picks its quotes by those in the whole value, so the part gets one of each kind.
            text = repr(value[:size] + value[:0].join(quote for quote in quotes if quote in value))
            # Labels are shorter than paths, and the end of the part may cut a path in half.
            if len(self.clean(text)) >= 2 * MAX_TEXT:
                return text
            size *= 2
        return repr(value)

    def container(self, value, kind, depth):
        if kind is dict:
            return "{" + ", ".join(f"{self.text(key, depth + 1)}: {self.text(item, depth + 1)}"
                                   for key, item in value.items()) + "}"
        items = [self.text(item, depth + 1) for item in value]
        if kind in (set, frozenset):
            return f"{kind.__name__}({{{', '.join(sorted(items))}}})"
        if kind is tuple:
            return "(" + ", ".join(items) + ("," if len(items) == 1 else "") + ")"
        return "[" + ", ".join(items) + "]"


class Call:
    """Hold what a caller passed and what it received."""

    __slots__ = "arguments", "result", "cut", "items", "size", "generator"

    def __init__(self, arguments):
        self.arguments, self.result, self.generator = arguments, None, None
        self.cut = False  # The text leaves out a part of the result.
        self.items, self.size = [], 0  # yielded values and the length of their text

    def add(self, text, cut):
        self.cut = self.cut or cut or self.size > MAX_TEXT
        if self.size <= MAX_TEXT:
            self.items.append(text)
            self.size += len(text)

    def outcome(self):
        return self.result or (f"yields {', '.join(self.items)}" if self.items else None)


class Recorder:
    """Watch calls that cross from outside the project into its code."""

    def __init__(self, root, places, repeating=False):
        self.root = str(root) + "/"
        self.shuffle, self.held = random.Random() if repeating else None, []
        self.ports, self.binding, self.audited = set(), [], False
        self.describe = Describe(places, self.ports)
        self.files = {}
        self.open = {}
        self.recorded = set()
        self.local = threading.local()
        self.test = None
        self.calls, self.tests, self.problems, self.failures = {}, {}, {}, {}
        self.omitted = {}
        self.executed = set()

    def origin(self, filename):
        """Return the project path and whether it holds tests. None means other code."""
        if filename not in self.files:
            inside = filename.startswith(self.root)
            relative = filename.removeprefix(self.root)
            self.files[filename] = (relative, is_test(relative)) if inside else None
        return self.files[filename]

    def active(self):
        if not hasattr(self.local, "frames"):
            self.local.frames = []
        return self.local.frames

    def thread(self):
        """Name a thread after the function it runs. In a pool, chance decides which of the equal threads gets a call."""
        if not hasattr(self.local, "thread"):
            self.local.thread = None
            frame = None if threading.get_ident() == threading.main_thread().ident else sys._getframe(1)
            while frame:
                if frame.f_code.co_filename != THREADING:
                    self.local.thread = frame.f_code.co_qualname
                frame = frame.f_back
        return self.local.thread

    def start(self, code, offset):
        if code is NEW_SOCKET and not self.audited:
            if self.test is None:
                return  # Some libraries open a socket when they are imported.
            # Python calls the hook for every event it knows, so tests without sockets should not pay for it.
            self.audited = True
            sys.addaudithook(self.audit)
        origin = self.origin(code.co_filename)
        if origin is None or origin[1]:
            return sys.monitoring.DISABLE
        path = origin[0]
        self.executed.add((path, code.co_qualname))
        if code.co_name == "<module>":
            self.move()
        if code.co_qualname in self.recorded:
            key = hash(sys._getframe(1))
            if self.followed(key):
                # The caller starts to read a generator that another function returned.
                self.active().append(key)
                return
            # Python 3.12.3 does not say when a program drops a generator halfway. A new frame can get its key.
            self.open.pop(key, None)
        if self.test is None or code.co_name.startswith("<") or code.co_name in COMPARISONS:
            return
        frame = sys._getframe(1)
        caller = frame.f_back and self.origin(frame.f_back.f_code.co_filename)
        frames = self.active()
        from_test = caller is not None and caller[1]
        if not from_test and (caller or frames):
            return
        name = self.name(path, code, frame)
        calls = self.calls.setdefault(self.test, {}).setdefault(name, {}).setdefault(self.thread(), [])
        if len(calls) >= MAX_CALLS:
            omitted = self.omitted.setdefault(self.test, {})
            omitted[name] = omitted.get(name, 0) + 1
            return
        record = Call(self.arguments(code, frame))
        calls.append(record)
        frames.append(self.keep(code, frame, record))
        self.move()

    def move(self):
        """Give new objects other addresses when a test runs again, so an order that depends on them varies."""
        if not self.shuffle:
            return
        blocks = [bytearray(size) for size in BLOCKS for _ in range(8)]
        self.shuffle.shuffle(blocks)
        self.held.append(blocks)
        del self.held[:-16]
        del blocks[::2]  # Python reuses the block that was freed last, so this must be the last step.

    def keep(self, code, frame, record):
        """Find the record again when this frame returns. Unlike id(), hash() is not reported to the audit hook."""
        key = hash(frame)
        self.recorded.add(code.co_qualname)
        self.open[key] = record
        return key

    def name(self, path, code, frame):
        """Name a decorated function after what the caller sees, not the wrapper around it."""
        if "<locals>" in code.co_qualname:
            wrapped = [value for value in map(frame.f_locals.get, code.co_freevars)
                       if isinstance(value, types.FunctionType) and self.origin(value.__code__.co_filename)]
            if len(wrapped) == 1:
                return f"{self.origin(wrapped[0].__code__.co_filename)[0]}::{wrapped[0].__qualname__}"
        return f"{path}::{code.co_qualname}"

    def arguments(self, code, frame):
        """Write a call as its caller could. Leave out defaults, so adding an optional parameter still matches."""
        values = frame.f_locals
        names = list(code.co_varnames[:code.co_argcount + code.co_kwonlyargcount])
        positional = names[:code.co_argcount]
        bound = positional and "." in code.co_qualname and positional[0] in ("self", "cls")
        function = self.function(code, values.get(positional[0]) if bound else None, frame.f_globals)
        if isinstance(function, property):
            return None
        defaults = dict(getattr(function, "__kwdefaults__", None) or {})
        given = getattr(function, "__defaults__", None) or ()
        defaults.update(zip(positional[len(positional) - len(given):], given))
        rest = code.co_varnames[len(names):]
        extra = values.get(rest[0], ()) if code.co_flags & VARARGS else ()
        parts, by_name = [], False
        for name in names[bool(bound):]:
            if name not in values:
                continue
            by_name = by_name or name not in positional
            text = self.describe(values[name])
            if not extra and name in defaults and (values[name] is defaults[name]
                                                  or text == self.describe(defaults[name])):
                by_name = True
                continue
            parts.append(f"{name}={text}" if by_name else text)
        parts.extend(map(self.describe, extra))
        if code.co_flags & VARKEYWORDS:
            options = values.get(rest[bool(code.co_flags & VARARGS)], {})
            parts.extend(f"{name}={self.describe(value)}" for name, value in options.items())
        return ", ".join(parts)

    @staticmethod
    def function(code, owner, names):
        """Find the function object behind running code. It holds the default values."""
        if owner is None:
            found = names.get(code.co_name)
        else:
            found = inspect.getattr_static(owner if isinstance(owner, type) else type(owner), code.co_name, None)
        if isinstance(found, property):
            return found
        found = getattr(found, "__func__", found)
        for _ in range(10):
            if getattr(found, "__code__", None) is code:
                return found
            found = getattr(found, "__wrapped__", None)
        return None

    def followed(self, key):
        """Tell whether an open record belongs to a returned generator."""
        return key in self.open and self.open[key].generator is not None

    def leave(self, code):
        if code.co_qualname not in self.recorded:
            return None, None  # Most calls stay inside the project. Looking at each frame would be slow.
        key = hash(sys._getframe(2))
        record = self.open.get(key)
        if record is not None and key in self.active():
            self.active().remove(key)
        return key, record

    def returned(self, code, offset, value):
        if self.origin(code.co_filename) is None and not code.co_flags & GENERATOR:
            return sys.monitoring.DISABLE  # Only project code and the generators it returns have a record.
        key, record = self.leave(code)
        if record is not None:
            del self.open[key]
            if code.co_flags & GENERATOR:
                record.result = record.outcome() or "yields nothing"
            elif isinstance(value, types.GeneratorType):
                self.follow(value, record)
            elif not code.co_flags & ASYNC_GENERATOR:
                record.result, record.cut = self.describe(value), self.describe.cut

    def follow(self, generator, record):
        """Note what the caller reads from a returned generator. Reading it here would take the values away."""
        if generator.gi_frame is None:
            record.result = "yields nothing"
            return
        key = hash(generator.gi_frame)
        if self.followed(key) or key in self.open and generator.gi_suspended:
            return  # The generator already belongs to an earlier call.

        def dropped(_):
            # Nothing runs when an unread generator goes away, and a later frame can get the same key.
            if self.open.get(key) is record:
                del self.open[key]

        self.keep(generator.gi_code, generator.gi_frame, record)
        record.generator = weakref.ref(generator, dropped)

    def raised(self, code, offset, error):
        key, record = self.leave(code)
        if record is not None:
            if not isinstance(error, GeneratorExit):
                record.result, record.cut = f"raises {type(error).__name__}", False
            del self.open[key]

    def yielded(self, code, offset, value):
        _, record = self.leave(code)
        if record is not None and code.co_flags & GENERATOR:
            # Describing each value of an endless generator would take too long.
            record.add(self.describe(value) if record.size <= MAX_TEXT else "", self.describe.cut)

    def resumed(self, code, offset, error=None):
        if code.co_qualname in self.recorded and (key := hash(sys._getframe(1))) in self.open:
            self.active().append(key)

    def audit(self, event, arguments):
        """Notice when a program asks for any free port. A port that it chose itself never gets here."""
        if event == "socket.bind" and isinstance(arguments[1], tuple) and arguments[1][1:2] == (0,):
            # An error here would reach the project. Without the port, its calls only stay unmatched.
            with contextlib.suppress(Exception):
                self.binding.append(weakref.ref(arguments[0]))
                sys.monitoring.set_local_events(TOOL, sys._getframe(1).f_code, sys.monitoring.events.INSTRUCTION)

    def bound(self, code, offset):
        """Read the port right after bind returns, because the caller may close the socket at once."""
        sys.monitoring.set_local_events(TOOL, code, 0)
        while self.binding:
            opened = self.binding.pop()()
            with contextlib.suppress(OSError, TypeError):
                self.ports.add(socket.SocketType.getsockname(opened)[1])

    def watch(self):
        monitoring = sys.monitoring
        events = monitoring.events
        monitoring.use_tool_id(TOOL, "undertow")
        handlers = {events.PY_START: self.start, events.PY_RETURN: self.returned, events.PY_UNWIND: self.raised,
                    events.PY_YIELD: self.yielded, events.PY_RESUME: self.resumed, events.PY_THROW: self.resumed}
        for event, handler in handlers.items():
            monitoring.register_callback(TOOL, event, handler)
        monitoring.set_events(TOOL, sum(handlers))
        monitoring.register_callback(TOOL, events.INSTRUCTION, self.bound)

    # The methods below are pytest hooks.

    def pytest_runtest_logstart(self, nodeid):
        self.test = nodeid
        self.tests[nodeid] = "passed"
        self.move()

    def pytest_runtest_logfinish(self):
        self.test = None

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failures.setdefault(report.nodeid, []).append(report.when)
        if report.outcome != "passed" and self.tests.get(report.nodeid) != "failed":
            self.tests[report.nodeid] = report.outcome
            if report.failed:
                crash = getattr(report.longrepr, "reprcrash", None)
                self.problems[report.nodeid] = (crash.message if crash else str(report.longrepr)).splitlines()[0][:300]

    def pytest_collectreport(self, report):
        if report.failed:
            self.problems[report.nodeid] = str(report.longrepr).strip().splitlines()[-1].removeprefix("E").strip()[:300]


def main():
    if sys.version_info < (3, 12):
        sys.exit("undertow try needs Python 3.12 or later in the project's environment.")
    output, temporary, *selection = sys.argv[1:]
    sys.argv[1:] = []
    from importlib.util import find_spec
    try:
        import pytest
    except ModuleNotFoundError as error:
        if error.name != "pytest":
            raise
        sys.exit(NO_PYTEST)

    root = Path.cwd()
    # Undertow selects tests to run them again.
    recorder = Recorder(root, [(temporary, "<tmp>"), (str(root), ".")], repeating=bool(selection))
    recorder.watch()
    # Worker processes would run the tests out of the recorder's sight.
    workers = ["-n0"] if find_spec("xdist") else []
    # A configuration inside the test folder would otherwise rename the tests when only some of them run.
    code = pytest.main(["-q", "-p", "no:cacheprovider", "--continue-on-collection-errors", f"--rootdir={root}",
                        f"--basetemp={temporary}/pytest", *workers, *selection], plugins=[recorder])
    sys.monitoring.set_events(TOOL, 0)
    # Without a result there is nothing to compare. A generator function that nobody reads leaves no record either.
    calls = {test: {name: [(record.arguments, result, record.cut, thread) for thread, records in threads.items()
                           for record in records if (result := record.outcome())]
                    for name, threads in functions.items()}
             for test, functions in recorder.calls.items()}
    Path(output).write_text(json.dumps({"code": int(code), "tests": recorder.tests,
                                        "problems": recorder.problems, "failures": recorder.failures,
                                        "calls": calls, "omitted": recorder.omitted,
                                        "executed": sorted(recorder.executed)}))


if __name__ == "__main__":
    main()
