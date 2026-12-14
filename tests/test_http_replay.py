"""Run the published example against real commits."""

import json
from pathlib import Path
import subprocess
import sys

from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "actions/behavior-replay/http_replay.py"
EXAMPLE = ROOT / "examples/http-replay"
ORDERS = (EXAMPLE / "orders.py").read_text()
CHANGED = ORDERS.replace('"discount": 0', '"discount": None')
CONFIG = (EXAMPLE / "undertow.yml").read_text()


class OrderReview(GitReviewTest):
    def test_incomplete_chunked_second_step_discards_the_whole_case(self):
        wire = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1\r\n0\r\n0\r\n"
        head = CHANGED.replace('self.reply(200, json.loads(ORDER.read_bytes()))',
                               f"self.wfile.write({wire!r})")
        self.comparison({"orders.py": ORDERS}, {"orders.py": head})
        report = self.review(CONFIG + "    - {method: GET, path: /orders/1}\n", expected=1)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["coverage"]["counts"], {"unavailable": 1})
        self.assertEqual(report["coverage"]["comparable"], 0)
        self.assertEqual(report["findings"], [])
        self.assertIn("step 2", report["cases"][0]["reason"])

    def review(self, config=CONFIG, expected=0):
        (self.worktree / "undertow.yml").write_text(config)
        (self.worktree / "orders.py").write_text("raise RuntimeError('dirty')")
        result = subprocess.run([sys.executable, "-IB", CLI, "--repo", self.worktree, "--against",
                                 "HEAD^", "--output", self.output], env=self.env, cwd=self.directory,
                                text=True, capture_output=True, timeout=55)
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return self.read_report()

    def test_only_discount_changes_on_fresh_orders(self):
        self.comparison({"orders.py": ORDERS}, {"orders.py": CHANGED})
        report = self.review()
        self.assertEqual(report["coverage"]["counts"], {"confirmed_difference": 1})
        finding, = report["findings"]
        for side, revision, value in (("base", self.base, 0), ("head", self.head, None)):
            self.assertEqual(finding[side]["revision"], revision)
            created, = finding[side]["observation"]["returned"]
            self.assertEqual(created, {"status": 201, "json": {"discount": value}})
            self.assertIs(type(created["json"]["discount"]), type(value))

    def test_request_identity_preserves_nested_payload_order(self):
        payload = '{"sku": {"a": 0, "b": 1}}'
        self.comparison({"orders.py": ORDERS.replace('{"sku": "tea"}', payload)},
                        {"orders.py": CHANGED.replace('{"sku": "tea"}', payload)})
        config = CONFIG.replace("{sku: tea}", payload)
        first, = self.review(config)["findings"]
        self.output = self.directory / "reordered"
        second, = self.review(config.replace('"a": 0, "b": 1', '"b": 1, "a": 0'))["findings"]
        self.assertEqual(first["base"], second["base"])
        self.assertEqual(first["head"], second["head"])
        self.assertNotEqual(first["case"]["input_sha256"], second["case"]["input_sha256"])
        self.assertNotEqual(first["evidence_id"], second["evidence_id"])
        self.assertNotIn("sku", (self.output / "report.json").read_text())

    def test_id_only_change_unchanged_and_public_rules_without_request_data(self):
        self.comparison({"orders.py": ORDERS}, {"orders.py": ORDERS.replace("uuid.uuid4().hex", "'other'")})
        report = self.review()
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1})
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["cases"][0]["case"]["responses"],
                         [{"body": "json", "ignore_json": ["request_id"]}])
        self.assertEqual(sorted(path.name for path in self.output.iterdir()), ["report.json", "summary.md"])
        for path in self.output.iterdir():
            self.assertNotIn("tea", path.read_text())
            self.assertIn("request_id", path.read_text())

    def test_interrupted_checkout_releases_listener_process_group_and_state(self):
        import os
        import signal
        import socket
        import time

        marker = self.directory / "started"
        source = f"""import json, os, socket, subprocess, sys, time
from pathlib import Path
listener = socket.socket(fileno=int(os.environ["UNDERTOW_FD"]))
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(6)"])
Path({str(marker)!r}).write_text(json.dumps([os.getpid(), child.pid, listener.getsockname()[1],
                                         os.environ["UNDERTOW_STATE"], os.getcwd()]))
time.sleep(6)
"""
        self.comparison({"orders.py": source}, {"orders.py": CHANGED})
        (self.worktree / "undertow.yml").write_text(CONFIG)
        with subprocess.Popen([sys.executable, "-IB", CLI, "--repo", self.worktree, "--against",
                               "HEAD^", "--output", self.output], env=self.env, cwd=self.directory,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as review:
            until = time.monotonic() + 5
            while not marker.exists() and time.monotonic() < until:
                time.sleep(.02)
            self.assertTrue(marker.exists())
            review.send_signal(signal.SIGINT)
            self.assertNotEqual(review.wait(timeout=4), 0)
        pid, child, port, state, tree = json.loads(marker.read_bytes())
        time.sleep(.15)
        for process in (pid, child):
            with self.assertRaises(ProcessLookupError):
                os.kill(process, 0)
        self.assertFalse(Path(state).exists())
        self.assertFalse(Path(tree).exists())
        with socket.socket() as client:
            self.assertNotEqual(client.connect_ex(("127.0.0.1", port)), 0)

    def test_status_and_header_only_changes_keep_application_errors(self):
        base = ORDERS.replace('self.send_response(status)', '''self.send_response(status)
        self.send_header("X-Mode", "old")''')
        head = base.replace('self.send_header("X-Mode", "old")',
                            'self.send_header("x-MODE", "new" if self.path == "/header" else "old")')
        head = head.replace("self.reply(404, {})", 'self.reply(500 if self.path == "/status" else 404, {})')
        self.comparison({"orders.py": base}, {"orders.py": head})
        report = self.review(CONFIG.split("cases:")[0] + """cases:
  status: [{method: GET, path: /status}]
  header: [{method: GET, path: /header, response: {headers: [x-mode]}}]
  control: [{method: GET, path: /same, response: {headers: [x-mode]}}]
""")
        self.assertEqual([case["disposition"] for case in report["cases"]],
                         ["confirmed_difference", "confirmed_difference", "unchanged"])
        status, header = report["findings"]
        self.assertEqual(status["base"]["observation"]["returned"], [{"status": 404}])
        self.assertEqual(status["head"]["observation"]["returned"], [{"status": 500}])
        for side, value in (("base", "old"), ("head", "new")):
            self.assertEqual(header[side]["observation"]["returned"],
                             [{"status": 404, "headers": {"x-mode": [value]}}])

    def test_one_sequence_one_finding_and_six_disposable_starts(self):
        import hashlib

        trace = self.directory / "trace"
        setup = f"""import time
with Path({str(trace)!r}).open("a") as log:
    print(json.dumps([Path("prepared").read_text(), str(ORDER), os.getcwd(),
        socket.fromfd(int(os.environ["UNDERTOW_FD"]), socket.AF_INET, socket.SOCK_STREAM).getsockname()[1],
        ORDER.exists()]), file=log)
"""
        source = ORDERS.replace("class Orders", setup + "\nclass Orders")
        build = 'from pathlib import Path\nPath("prepared").write_text("base")'
        self.comparison({"orders.py": source, "build.py": build},
                        {"orders.py": source.replace('"discount": 0', '"discount": None'),
                         "build.py": build.replace("base", "head")})
        sequence = CONFIG + """    - method: GET
      path: /orders/1
      response: {body: json, fields: [discount]}
prepare: [[python3, ./build.py]]
"""
        report = self.review(sequence)
        self.assertEqual(report["coverage"]["planned"], 1)
        finding, = report["findings"]
        for side, value in (("base", 0), ("head", None)):
            self.assertEqual(finding[side]["observation"]["returned"],
                             [{"status": 201, "json": {"discount": value}}, {"status": 200, "json": {"discount": value}}])
        calls = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertEqual([item[0] for item in calls], ["base", "base", "head", "head", "base", "head"])
        for column in (1, 2, 3):
            self.assertEqual(len({item[column] for item in calls}), 6)
        for _, order, tree, _, dirty in calls:
            self.assertFalse(dirty)
            self.assertFalse(Path(order).parent.exists())
            self.assertFalse(Path(tree).exists())
        payload = {key: value for key, value in finding.items() if key != "evidence_id"}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(finding["evidence_id"], digest)
        self.assertEqual(report["cases"][0]["evidence_id"], digest)
        self.output = self.directory / "repeat"
        self.assertEqual(self.review(sequence), report)

    def test_missing_to_null_and_zero_to_false_each_reproduce(self):
        source = ORDERS.replace("self.reply(404, {})",
                                'self.reply(200, {} if self.path == "/absent" else {"discount": 0})')
        changed = source.replace('{} if self.path == "/absent" else {"discount": 0}',
                                 '{"discount": None if self.path == "/absent" else False}')
        self.comparison({"orders.py": source}, {"orders.py": changed})
        report = self.review(CONFIG.split("cases:")[0] + """cases:
  absent: [{method: GET, path: /absent, response: {body: json, fields: [discount]}}]
  zero: [{method: GET, path: /zero, response: {body: json, fields: [discount]}}]
""")
        absent, zero = report["findings"]
        self.assertEqual(absent["base"]["observation"]["returned"][0]["json"], {})
        self.assertEqual(absent["head"]["observation"]["returned"][0]["json"], {"discount": None})
        self.assertIs(type(zero["base"]["observation"]["returned"][0]["json"]["discount"]), int)
        self.assertIs(zero["head"]["observation"]["returned"][0]["json"]["discount"], False)

    def test_unignored_random_id_and_external_state_cannot_produce_findings(self):
        counter = self.directory / "counter"
        source = ORDERS.replace('order = {"discount": 0}', f'''counter = Path({str(counter)!r})
        count = int(counter.read_text()) if counter.exists() else 0
        counter.write_text(str(count + 1))
        order = {{"discount": 0 if count < 4 else None}}''')
        self.comparison({"orders.py": source}, {"orders.py": CHANGED})
        config = CONFIG + """  unstable:
    - method: POST
      path: /orders
      json: {sku: tea}
      response: {body: json}
"""
        report = self.review(config, expected=1)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["coverage"]["counts"], {"unstable": 1, "unconfirmed": 1})
        self.assertEqual(report["findings"], [])
        self.assertEqual(counter.read_text(), "5")

    def test_proxy_settings_and_request_fixture_stay_outside_saved_evidence(self):
        import socket

        with socket.socket() as proxy:
            proxy.bind(("127.0.0.1", 0))
            proxy.listen()
            proxy.settimeout(.1)
            for key in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "https_proxy"):
                self.env[key] = f"http://127.0.0.1:{proxy.getsockname()[1]}"
            self.env.update(NO_PROXY="", no_proxy="")
            source = ORDERS.replace('{"sku": "tea"}', '{"sku": "fixture-note"}')
            source = source.replace('class Orders', '''assert not any(k.lower().endswith("_proxy") for k in os.environ)
print("service output")
class Orders''')
            self.comparison({"orders.py": source}, {"orders.py": source.replace('"discount": 0', '"discount": None')})
            report = self.review(CONFIG.replace("tea", "fixture-note").replace("  ready:", "  startup_ms: 1200\n  ready:"))
            with self.assertRaises(TimeoutError):
                proxy.accept()
        self.assertEqual(report["startup_ms"], 1200)
        for path in self.output.iterdir():
            for private in ("fixture-note", "./orders.py", "service output", "/orders", "sku"):
                self.assertNotIn(private, path.read_text())
        first, = report["findings"]
        self.output = self.directory / "other"
        changed = self.review(CONFIG.replace("tea", "fixture-note").replace("  ready:", "  startup_ms: 1500\n  ready:"))
        self.assertNotEqual(changed["findings"][0]["evidence_id"], first["evidence_id"])
