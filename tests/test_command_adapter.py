"""Real v1 command worker in disposable snapshots."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.protocol import Adapter, ProtocolError

WORKER = ROOT / "src/undertow/command/worker.py"


class CommandAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tree = Path(self.enterContext(TemporaryDirectory()))
        self.adapter = Adapter([sys.executable, "-IB", WORKER])

    def execute(self, program, inputs=(None,), **settings):
        (self.tree / "app.py").write_text(program)
        definition = {"version": 1, "command": ["python3", "./app.py", "{input}"], **settings}
        result = self.adapter.call("execute", snapshot=self.tree, revision="a" * 40,
                                   scenario={"id": "sample", "definition": definition},
                                   cases=[{"id": f"id{i}", "input": value} for i, value in enumerate(inputs)])
        return [case["outcome"] for case in result["cases"]]

    def test_only_execute_with_typed_literal_arguments_and_explicit_environment(self):
        self.assertEqual(self.adapter.operations, {"execute"})
        literal = 'a b; $(echo nope) * {json} "$REGION"'
        inputs = [literal, False, 0, None, [1, {"a": True}]]
        outcomes = self.execute("""import json, os, sys
print(json.dumps([sys.argv[1], json.loads(sys.argv[2]), len(sys.argv), os.environ.get("REGION"),
                  os.environ.get("USER"), sys.stdin.read()]))
""", inputs, command=["python3", "./app.py", "{input}", "{json}"], env={"REGION": "two words"})
        for outcome, value, raw in zip(outcomes, inputs, [literal, "false", "0", "null", '[1,{"a":true}]'], strict=True):
            self.assertEqual(outcome["exit"]["status"], 0)
            self.assertEqual(outcome["exit"]["stdout"], json.dumps([raw, value, 3, "two words", None, ""]) + "\n")

    def test_invalid_direct_request_is_rejected_before_execution(self):
        with self.assertRaisesRegex(ProtocolError, "invalid_request"):
            self.execute("raise SystemExit(0)", env={"PATH": "."})

    def test_prepare_in_order_then_give_each_case_a_clean_copy(self):
        (self.tree / "prepare.py").write_text("""from pathlib import Path
import os, sys
if sys.argv[1] == "first":
    Path("start").write_text(os.environ["REGION"])
else:
    Path("built").write_text(Path("start").read_text() + " ready")
""")
        outcomes = self.execute("""from pathlib import Path
import os
print(Path("built").read_text())
Path("built").unlink()
for name in ("HOME", "TMPDIR"):
    (Path(os.environ[name]) / "marker").touch(exist_ok=False)
""", [1, 2], prepare=[["python3", "./prepare.py", "first"], ["python3", "./prepare.py", "last"]],
                                env={"REGION": "west"})
        self.assertEqual(outcomes, [{"exit": {"status": 0, "stdout": "west ready\n", "stderr": ""}}] * 2)

    def test_missing_tools_and_escaping_or_missing_entry_points_are_unavailable(self):
        (self.tree / "outside").symlink_to(sys.executable)
        for argv, reason in ((["undertow-missing-tool", "./app.py"], "executable"),
                             (["python3", "./missing.py"], "snapshot"), (["./outside"], "snapshot")):
            with self.subTest(argv=argv):
                outcome, = self.execute("", command=argv)
                self.assertIn(reason, outcome["unavailable"])

    def test_bounded_execution_cleans_children_on_timeout_overflow_failure_and_success(self):
        import time

        for action, diagnostic in (("time.sleep(1)", "timeout"), ("print('x' * 70000)", "output limit"),
                                   ("sys.exit(4)", "preparation step 1: exited with status 4"), ("pass", None)):
            with self.subTest(action=action):
                marker = self.tree.parent / (self.tree.name + "-leak")
                self.addCleanup(marker.unlink, missing_ok=True)
                child = f"import time, pathlib; time.sleep(0.5); pathlib.Path({str(marker)!r}).touch()"
                program = f"""import subprocess, time, sys
subprocess.Popen([sys.executable, "-c", {child!r}], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
{action}
"""
                if action == "sys.exit(4)":
                    with self.assertRaisesRegex(ProtocolError, diagnostic):
                        self.execute(program, prepare=[["python3", "./app.py"]])
                else:
                    outcome, = self.execute(program, timeout_ms=200)
                    if diagnostic:
                        self.assertIn(diagnostic, outcome.get("unavailable", "observed"))
                    else:
                        self.assertEqual(outcome["exit"]["status"], 0)
                time.sleep(0.65)
                self.assertFalse(marker.exists())

    def test_malformed_json_is_unavailable_beside_a_valid_null(self):
        outcomes = self.execute("import sys; print(sys.argv[1])",
                                ['{"a":1,"a":0}', 'NaN', 'true false', '9007199254740993.0', 'null'], compare={"stdout": "json"})
        for result in outcomes[:-1]:
            self.assertIn("JSON", result["unavailable"])
        self.assertEqual(outcomes[-1], {"exit": {"status": 0, "stderr": "", "json": None}})

    def test_aggregate_oversize_is_a_diagnostic_not_an_adapter_crash(self):
        with self.assertRaisesRegex(ProtocolError, "unavailable.*size limit"):
            self.execute("print('x' * 60000)", range(5))

    def test_stderr_is_exact_and_status_is_observed_even_with_both_streams_ignored(self):
        program = "import sys; sys.stderr.buffer.write(b'warning  \\r\\n'); sys.exit(7)"
        self.assertEqual(self.execute(program, compare={"stdout": "ignore"}),
                         [{"exit": {"status": 7, "stderr": "warning  \r\n"}}])
        self.assertEqual(self.execute(program, compare={"stdout": "ignore", "stderr": "ignore"}),
                         [{"exit": {"status": 7}}])

    def test_preparation_cannot_follow_a_local_executable_out_of_the_snapshot(self):
        (self.tree / "prep").symlink_to(sys.executable)
        with self.assertRaisesRegex(ProtocolError, "preparation step 1.*snapshot"):
            self.execute("pass", prepare=[["./prep", "./app.py"]])
