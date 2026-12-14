"""The editor schema, YAML reader and checkout enforce local destinations."""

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

CONFIG = load(ROOT / "examples/http-replay/undertow.yml", adapter="http")
STEP = CONFIG["cases"]["create"][0]


class HTTPConfiguration(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "undertow.yml"
        schema = json.loads((ROOT / "schema/undertow-v1.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        self.schema = Draft202012Validator(schema)

    def reject(self, **changes):
        settings = CONFIG | changes
        with self.subTest(changes=changes):
            self.assertFalse(self.schema.is_valid(settings))
            self.path.write_text(json.dumps(settings))
            with self.assertRaisesRegex(ValueError, "configuration"):
                load(self.path, adapter="http")

    def test_only_reviewed_local_paths_and_specific_ignore_names(self):
        self.schema.validate(CONFIG)
        for path in ("https://example.invalid", "//outside", "/\\host", "/%2Fhost", "/@host",
                     "/a/../b", "/a#b", "/a?x=1", "/x\n", "/x\r\nHost: outside", " /x", "file:///tmp"):
            self.reject(http=CONFIG["http"] | {"ready": path})
            self.reject(cases={"a": [STEP | {"path": path}]})
        for names in ([], ["*"], [""], ["a.b"], ["**"], ["a", "a"], ["id\n"], [None]):
            self.reject(cases={"a": [STEP | {"response": {"body": "json", "ignore_json": names}}]})
        for changes in ({"env": {"HTTP_PROXY": "proxy"}}, {"command": ["./run"]}, {"cases": {"a": []}},
                        {"timeout_ms": 0}, {"http": {"start": ["python3", "../outside"], "ready": "/"}}):
            self.reject(**changes)

    def test_invalid_settings_never_echo_private_values_or_start_git(self):
        bad = STEP | {"method": "private-method", "json": {"value": "private-input"}}
        self.path.write_text(json.dumps(CONFIG | {"cases": {"a": [bad]}}))
        result = subprocess.run([sys.executable, "-IB", ROOT / "actions/behavior-replay/http_replay.py",
                                 "--repo", self.path.parent, "--against", "HEAD", "--output", self.path.parent / "out"],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("private", result.stderr)
        self.assertIn("method", result.stderr)
        self.assertFalse((self.path.parent / "out").exists())

    def test_supported_rules_fit_one_to_eight_steps_and_reject_secret_headers(self):
        for method in ("GET", "PUT", "PATCH", "DELETE", "POST"):
            step = {"method": method, "path": "/", "response": {"body": "text", "headers": ["X-Mode"]}}
            config = CONFIG | {"cases": {"a": [step] * 8}, "http": CONFIG["http"] | {"startup_ms": 400}}
            self.schema.validate(config)
            self.path.write_text(json.dumps(config))
            self.assertEqual(load(self.path, adapter="http"), config)
        self.reject(cases={"a": [STEP] * 9})
        self.reject(http=CONFIG["http"] | {"startup_ms": 8001})
        self.reject(http=CONFIG["http"] | {"startup_ms": 0})
        self.reject(cases={"a": [STEP | {"method": "CONNECT"}]})
        for name in ("Authorization", "Cookie", "set-cookie", "X-api-KEY", "X-Token", "*"):
            self.reject(cases={"a": [STEP | {"response": {"headers": [name]}}]})
        for rules in ({"ignore_json": ["id"]}, {"body": "text", "fields": ["discount"]},
                      {"body": "json", "ignore_json": ["id"], "fields": ["id"]}):
            self.reject(cases={"a": [STEP | {"response": rules}]})
