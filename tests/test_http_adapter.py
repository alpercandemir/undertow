"""Real HTTP service processes at the protocol v1 boundary."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.protocol import Adapter, ProtocolError

WORKER = ROOT / "src/undertow/http/worker.py"
ORDERS = (ROOT / "examples/http-replay/orders.py").read_text()
CREATE = {"method": "POST", "path": "/orders", "json": {"sku": "tea"},
          "response": {"body": "json", "ignore_json": ["request_id"]}}
SERVICE = {"start": ["python3", "./orders.py"], "ready": "/ready"}


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = Adapter([sys.executable, "-IB", WORKER])

    def setUp(self):
        self.tree = Path(self.enterContext(TemporaryDirectory()))

    def execute(self, source=ORDERS, *cases, service=SERVICE, **settings):
        (self.tree / "orders.py").write_text(source)
        definition = {"version": 1, "http": service, **settings}
        result = self.adapter.call("execute", snapshot=self.tree, revision="a" * 40,
                                   scenario={"id": "orders", "definition": definition},
                                   cases=[{"id": f"id{i}", "input": steps}
                                          for i, steps in enumerate(cases or ([CREATE],))])
        return [case["outcome"] for case in result["cases"]]

    def test_basic_capability_and_validation_before_preparation(self):
        self.assertEqual(self.adapter.operations, {"execute"})
        with self.assertRaisesRegex(ProtocolError, "invalid_request.*path"):
            self.execute(ORDERS, [CREATE | {"path": "//outside"}], prepare=[["missing-tool"]])

    def test_readiness_retries_but_distinguishes_startup_failure_and_timeout(self):
        slow = "import time\ntime.sleep(.1)\n" + ORDERS.replace(
            "self.reply(200, {})", """marker = ORDER.with_name("ready")
            self.reply(200 if marker.exists() else 503, {})
            marker.touch()""")
        self.assertEqual(self.execute(slow, service=SERVICE | {"startup_ms": 1200}),
                         [{"returned": [{"status": 201, "json": {"discount": 0}}]}])
        for source, reason in (("import missing_dependency", "exited before readiness"),
                               ("import time; time.sleep(3)", "readiness timeout"),
                               (ORDERS.replace("self.reply(200,", "self.reply(503,"), "readiness timeout")):
            with self.subTest(reason=reason):
                outcome, = self.execute(source, service=SERVICE | {"startup_ms": 300})
                self.assertIn(reason, outcome["unavailable"])

    def test_port_failures_are_distinct_from_missing_program_or_bad_preparation(self):
        # Supply OS failures at the socket boundary in a fresh v1 worker.
        for name in ("socket", "socket.bind"):
            launcher = f"""import runpy, sys
from unittest.mock import patch
with patch('socket.{name}', side_effect=OSError('private context')):
    runpy.run_path({str(WORKER)!r}, run_name='__main__')
"""
            self.adapter = Adapter([sys.executable, "-IB", "-c", launcher])
            outcome, = self.execute()
            self.assertIn("loopback port", outcome["unavailable"])
            self.assertNotIn("private", str(outcome))
        self.adapter = type(self).adapter
        outcome, = self.execute(service=SERVICE | {"start": ["missing-tool", "./orders.py"]})
        self.assertIn("executable", outcome["unavailable"])
        with self.assertRaisesRegex(ProtocolError, "preparation step 1: exited with status 7"):
            self.execute("raise SystemExit(7)", prepare=[["python3", "./orders.py"]])

    def test_text_and_named_json_fields_preserve_missing_null_and_nested_values(self):
        source = ORDERS.replace('self.reply(409, {})', '''self.reply(409, {"n": None, "zero": 0, "flag": False,
                                  "nested": {"request_id": 7}, "extra": "omit"})''')
        step = CREATE | {"path": "/other"}
        selected = step | {"response": {"body": "json", "fields": ["n", "missing", "zero", "flag", "nested"]}}
        text = step | {"response": {"body": "text"}}
        outcomes = self.execute(source, [selected], [text], [step])
        first, second, third = [item["returned"][0] for item in outcomes]
        self.assertEqual(json.dumps(first["json"], sort_keys=True),
                         '{"flag": false, "n": null, "nested": {"request_id": 7}, "zero": 0}')
        self.assertEqual(second["text"], '{"n": null, "zero": 0, "flag": false, "nested": {"request_id": 7}, "extra": "omit"}')
        self.assertEqual(third["json"]["nested"], {"request_id": 7})

    def test_ignore_cannot_remove_objects_or_the_entire_observation_body(self):
        for value in ('{"request_id": {"discount": 0}, "qty": 1}', '{"request_id": 0}', '[]'):
            source = ORDERS.replace("dict(order, request_id=uuid.uuid4().hex)", value)
            outcome, = self.execute(source)
            self.assertIn("ignore_json", outcome["unavailable"])

    def test_malformed_and_oversized_responses_never_compare_even_status_only(self):
        for raw, reason in (
            (b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n", "malformed"),
            (b"HTTP/1.0 200 OK\r\nX-A: " + b"a" * 35000 + b"\r\nX-B: " + b"b" * 35000 + b"\r\n\r\n", "size limit"),
            (b"invalid\r\n", "malformed"),
            (b"HTTP/1.0 200 OK\r\nBad\r\n\r\n", "malformed"),
            (b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\nshort", "malformed"),
            (b"HTTP/1.0 200 OK\r\nContent-Length: 1\r\nContent-Length: 2\r\n\r\n12", "malformed"),
            (b"HTTP/1.1 200 OK\r\nContent-Length: 65537\r\n\r\n", "size limit"),
            (b"HTTP/1.0 200 OK\r\n\r\n" + b"x" * 65537, "size limit"),
        ):
            with self.subTest(wire=raw[:48]):
                source = ORDERS.replace('self.reply(201, dict(order, request_id=uuid.uuid4().hex))',
                                        f"self.wfile.write({raw!r})")
                outcome, = self.execute(source, [CREATE | {"response": {}}])
                self.assertIn(reason, outcome.get("unavailable", "observed"))

    def test_chunked_responses_require_complete_framing_including_readiness(self):
        headers = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
        create = 'self.reply(201, dict(order, request_id=uuid.uuid4().hex))'
        step = CREATE | {"response": {"body": "json"}}

        def service(chunks, reply=create):
            return ORDERS.replace(reply, f"self.wfile.write({headers + chunks!r})")

        for chunks, value in ((b"1\r\n0\r\n0\r\n\r\n", 0),
                              (b"1\r\n1\r\n1\r\n2\r\n0\r\nX-Note: end\r\n\r\n", 12)):
            outcome, = self.execute(service(chunks), [step])
            self.assertEqual(outcome, {"returned": [{"status": 200, "json": value}]})

        for chunks in (b"1\r\n0XX0\r\n\r\n", b"1\r\n0\r\n0\r\n", b"1\n0\r\n0\r\n\r\n",
                       b"2\r\n0", b"+1\r\n0\r\n0\r\n\r\n", b"0\r\nbroken\r\n\r\n",
                       b"1\r\n0\r\n0\r\nX-Note: end\r\n", b"1\r\n0\r\n0\r\n\n"):
            with self.subTest(chunks=chunks):
                for outcome in self.execute(service(chunks), [step], [CREATE | {"response": {}}]):
                    self.assertIn("malformed", outcome.get("unavailable", "observed"))
        outcome, = self.execute(service(b"0\r\n", "self.reply(200, {})"))
        self.assertIn("malformed", outcome.get("unavailable", "ready"))
        for chunks, reason in ((b"1\r\n0\r\n10000\r\n", "size limit"),
                               (b"1;note=test\r\n0\r\n0\r\n\r\n", "unsupported")):
            outcome, = self.execute(service(chunks), [step])
            self.assertIn(reason, outcome["unavailable"])

    def test_invalid_selected_bodies_are_unavailable(self):
        for data, mode in ((b'{"n":0,"n":false}', "json"), (b'NaN', "json"),
                           (b'private input', "json"), (b'\xff', "text")):
            source = ORDERS.replace("body = json.dumps(data).encode()", f"body = {data!r}")
            outcome, = self.execute(source, [CREATE | {"response": {"body": mode}}])
            self.assertIn("JSON" if mode == "json" else "UTF-8", outcome["unavailable"])
            self.assertNotIn("private", str(outcome))

    def test_total_deadline_even_for_continuous_data_and_cleanup_after_every_exit(self):
        import os
        import socket
        import time

        trace = self.tree.parent / (self.tree.name + ".trace")
        self.addCleanup(trace.unlink, missing_ok=True)
        setup = f"""import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)"])
Path({str(trace)!r}).write_text(json.dumps([os.getpid(), child.pid, str(ORDER.parent), os.getcwd(),
    socket.fromfd(int(os.environ["UNDERTOW_FD"]), socket.AF_INET, socket.SOCK_STREAM).getsockname()[1]]))
"""
        source = ORDERS.replace("class Orders", setup + "\nclass Orders")
        for action, reason in (("pass", None), ("raise RuntimeError('private')", "malformed"),
                               ("""self.wfile.write(b"HTTP/1.0 200 OK\\r\\n\\r\\n")
        for _ in range(20):
            self.wfile.write(b"x")
            time.sleep(.03)""", "request timeout")):
            with self.subTest(reason=reason):
                program = source.replace("order = ", action + "\n        order = ")
                outcome, = self.execute(program, [CREATE | {"response": {}}], timeout_ms=150)
                if reason:
                    self.assertIn(reason, outcome.get("unavailable", "observed"))
                else:
                    self.assertIn("returned", outcome)
                parent, child, state, tree, port = json.loads(trace.read_bytes())
                time.sleep(.08)
                for pid in (parent, child):
                    with self.assertRaises(ProcessLookupError):
                        os.kill(pid, 0)
                self.assertFalse(Path(state).exists())
                self.assertFalse(Path(tree).exists())
                with socket.socket() as client:
                    self.assertNotEqual(client.connect_ex(("127.0.0.1", port)), 0)

    def test_redirects_on_readiness_and_requests_cannot_contact_another_listener(self):
        import socket

        with socket.socket() as trap:
            trap.bind(("127.0.0.1", 0))
            trap.listen()
            trap.settimeout(.1)
            location = f"http://127.0.0.1:{trap.getsockname()[1]}/private"
            for status in ("200", "201"):
                source = ORDERS.replace("self.send_response(status)", f"""self.send_response(307 if status == {status} else status)
        self.send_header("Location", {location!r})""")
                outcome, = self.execute(source, service=SERVICE | {"startup_ms": 400})
                self.assertIn("redirect", outcome.get("unavailable", "observed"))
                self.assertNotIn("private", str(outcome))
            with self.assertRaises(TimeoutError):
                trap.accept()

    def test_incomplete_sequence_never_supplies_partial_evidence_or_contaminates_next_case(self):
        source = ORDERS.replace('self.reply(200, json.loads(ORDER.read_bytes()))', 'raise RuntimeError("private")')
        read = {"method": "GET", "path": "/orders/1"}
        failed, clean = self.execute(source, [CREATE, read], [read, CREATE])
        self.assertEqual(clean, {"returned": [{"status": 404}, {"status": 201, "json": {"discount": 0}}]})
        self.assertEqual(set(failed), {"unavailable"})
        self.assertIn("step 2: malformed HTTP response", failed["unavailable"])
