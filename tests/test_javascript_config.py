"""The editor and both checkout commands agree on native scenarios."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.command.config import load

VALID = {"version": 1, "name": "query", "javascript": {"module": "./src/api.ts", "export": "query"},
         "cases": {"omit": [], "typed": [None, False, 0, 1.25, {}, ["value"]]}}


class NativeConfiguration(unittest.TestCase):
    def test_checkout_help_describes_the_native_timeout(self):
        output = subprocess.check_output([sys.executable, "-IB", ROOT / "actions/behavior-replay/javascript.py",
                                          "--help"], text=True)
        self.assertIn("Per invocation", output)
        self.assertNotIn("preparation step", output)

    def test_only_sources_and_argument_lists_are_valid(self):
        schema = Draft202012Validator(json.loads((ROOT / "schema/undertow-v1.schema.json").read_bytes()))
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "undertow.yml"
        path.write_text(json.dumps(VALID))
        schema.validate(VALID)
        self.assertEqual(load(path, adapter="javascript"), VALID)
        with self.assertRaisesRegex(ValueError, "command"):
            load(path)
        invalid = [{"command": ["./script"]}, {"env": {}}, {"compare": {}}, {"prepare": []},
                   {"cases": {"empty": {}}}, {"repeats": 1}, {"javascript": {"module": "./test.js"}},
                   {"javascript": {"module": "./test.js", "export": "x()"}}]
        for name in ("installed", "./../lib.js", "./lib.jsx", "./node_modules/lib.js", "./api.d.ts", "./bad.js\n"):
            invalid.append({"javascript": {"module": name, "export": "query"}})
        for change in invalid:
            with self.subTest(change=change):
                config = VALID | change
                path.write_text(json.dumps(config))
                self.assertFalse(schema.is_valid(config))
                with self.assertRaisesRegex(ValueError, "configuration"):
                    load(path, adapter="javascript")

    def test_unsafe_nested_integer_stops_before_git_with_case_location(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "undertow.yml").write_text(json.dumps(VALID | {"cases": {"large": [{"n": 2**53 + 1}]}}))
        result = subprocess.run([sys.executable, "-IB", ROOT / "actions/behavior-replay/javascript.py",
                                 "--repo", root, "--against", "missing", "--output", root / "review"],
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("cases.large", result.stderr)
        self.assertIn("safe integer", result.stderr)
        self.assertFalse((root / "review").exists())
