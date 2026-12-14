"""The editor schema and checkout validator must accept the same JSON shapes."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
VALID = {"version": 1, "name": "shipping", "cases": {"below": 49, "equal": 50, "above": 51},
         "command": ["python3", "./shipping.py", "{input}"]}


class ConfigurationTests(unittest.TestCase):
    def test_editor_and_runtime_agree_on_command_settings(self):
        from undertow.command.config import load

        schema = json.loads((ROOT / "schema/undertow-v1.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "undertow.yml"
            for changes in ({}, {"command": ["./dist/price", "{json}"], "prepare": [["cc", "main.c"]],
                                "compare": {"stdout": "json", "stderr": "ignore", "ignore_json": ["time"]},
                                "env": {"REGION": "west"}, "repeats": 3, "timeout_ms": 500, "max_findings": 2}):
                config = VALID | changes
                validator.validate(config)
                path.write_text(json.dumps(config))
                self.assertEqual(load(path), config)
            for changes in (
                {"version": 2}, {"version": True}, {"name": " "}, {"cases": {}}, {"cases": {"": 1}},
                {"cases": {f"c{i}": i for i in range(41)}}, {"command": "echo {input}"},
                {"command": []}, {"command": ["/tmp/project"]}, {"command": ["./../other"]},
                {"command": ["python3", "installed"]}, {"command": ["./app", False]},
                {"command": ["./app", "./../escape"]}, {"command": ["./app", "dir/../../outside"]},
                {"command": ["./app", "{typo}"]}, {"prepare": [["cc", "{input}"]]},
                {"prepare": [[]]}, {"env": {"PATH": "."}}, {"env": {"VAR": 4}},
                {"timeout_ms": 0}, {"timeout_ms": 8001}, {"max_findings": 41},
                {"repeats": 1}, {"repeats": 6}, {"compare": {"status": "ignore"}},
                {"compare": {"ignore_json": ["time"]}}, {"compare": {"stdout": "raw"}},
                {"shell": True},
            ):
                with self.subTest(changes=changes):
                    config = VALID | changes
                    self.assertFalse(validator.is_valid(config))
                    path.write_text(json.dumps(config))
                    with self.assertRaisesRegex(ValueError, "configuration"):
                        load(path)

    def test_yaml_preserves_json_types_and_rejects_ambiguous_or_unencodable_values(self):
        from undertow.command.config import load

        header = 'version: 1\nname: on\ncommand: [./app, "{input}"]\n'
        with TemporaryDirectory() as directory:
            path = Path(directory) / "undertow.yml"
            path.write_text(header + 'cases: {yes: [null, false, 0, 1e2, "001", 2026-12-14]}')
            self.assertEqual(json.dumps(load(path)["cases"]), '{"yes": [null, false, 0, 100.0, "001", "2026-12-14"]}')
            for body in ('{a: 1, a: 2}', '{a: {b: true, b: false}}', '{a: &v 3, b: *v}',
                         '{a: !!set {a: null}}', '{a: 1e999}', '{a: 9007199254740993.0}', '{a: }', '{a: "a\\0b"}',
                         '{a: 1}\nname: two', '{a: [', '{a: 1}\n---\n{}', 'a: ' + 'x' * 270000):
                with self.subTest(body=body[:32]):
                    path.write_text(header + "cases: " + body)
                    with self.assertRaisesRegex(ValueError, "configuration"):
                        load(path)
