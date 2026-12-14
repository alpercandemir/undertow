import json
import subprocess
import sys

from fixtures import ACTION, GitReviewTest


SCRIPT = ACTION.parent / "behavior-replay" / "discover.py"
EXPORT = SCRIPT.with_name("write_test.py")
REVIEW = SCRIPT.with_name("review.py")
EVALUATION = SCRIPT.parents[2] / "evaluation"
HTTPX_REPORT = EVALUATION / "results/httpx-query-params/report.json"
HTTPX_PROBE = EVALUATION / "probes/httpx_query_params.py"
V2_REPORT = SCRIPT.parents[2] / "tests/data/behavior-v2.json"
MULTI_CASES = {"stock": 1, "control": 0, "invalid": -1}
STOCK = """def quote(value):
    if value < 0:
        raise ValueError("invalid quantity")
    return {"stock": 0} if value else None
"""
CHANGED_STOCK = STOCK.replace("ValueError", "TypeError").replace('"stock": 0', '"stock": False')
QUOTE = """def quote(value):
    if value < 0:
        raise ValueError("invalid quantity")
    return 1
"""
MARKER = """from pathlib import Path

def quote(value):
    marker = Path("marker")
    if value == "A":
        marker.touch()
        return 0
    if value == "B":
        return 1 if marker.exists() else 0
    return 3
"""
ROUNDING = """from decimal import Decimal, ROUND_HALF_UP

RATE = Decimal("0.10")
CENT = Decimal("0.01")

def quote(prices: list[Decimal]):
    subtotal = sum(prices)
    discount = sum((price * RATE).quantize(CENT, rounding=ROUND_HALF_UP) for price in prices)
    return {"discount": discount, "amount_due": subtotal - discount}
"""


class BehaviorReplayTests(GitReviewTest):
    def export_draft(self, report, probe, *options):
        self.draft = self.directory / "draft.py"
        return subprocess.run(
            [sys.executable, "-IB", EXPORT, "--report", report, "--probe", probe,
             "--expect", "head", "--output", self.draft, *options],
            env=self.env, capture_output=True, timeout=20, text=True)

    def test_saved_v1_httpx_finding_still_exports_the_reviewed_draft(self):
        result = self.export_draft(HTTPX_REPORT, HTTPX_PROBE, "--finding",
                                   "5d4627d854cdc6d6d5f090787e22e421745a3f7819ab5f3b2664ead3160ef71f")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.draft.read_bytes(), HTTPX_REPORT.with_name("test_undertow_regression.py").read_bytes())

    def test_unknown_report_version_is_rejected_before_drafting(self):
        report = json.loads(HTTPX_REPORT.read_bytes())
        report["schema_version"] = 99
        path = self.directory / "future.json"
        path.write_text(json.dumps(report))
        result = self.export_draft(path, HTTPX_PROBE)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unsupported behavior report version 99", result.stderr)
        self.assertFalse(self.draft.exists())

    def test_saved_v2_draft_selects_by_id_independent_of_display_order(self):
        report = json.loads(V2_REPORT.read_bytes())
        chosen = report["findings"][1]["evidence_id"]
        report["findings"].reverse()
        path = self.directory / "reordered.json"
        path.write_text(json.dumps(report))
        result = self.export_draft(path, self.quote_probe(MULTI_CASES), "--finding", chosen)
        self.assertEqual(result.returncode, 0, result.stderr)
        test = self.draft.read_text()
        self.assertIn("probe(-1)", test)
        self.assertIn("expected = {'raised': 'TypeError'}", test)
        self.assertNotIn("probe(1)", test)

    def test_v2_cannot_reassign_an_id_to_different_evidence(self):
        report = json.loads(V2_REPORT.read_bytes())
        first, later = report["findings"]
        first["evidence_id"] = later["evidence_id"]
        path = self.directory / "invalid.json"
        path.write_text(json.dumps(report))
        result = self.export_draft(path, self.quote_probe(MULTI_CASES), "--finding", later["evidence_id"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("evidence ID", result.stderr)
        self.assertFalse(self.draft.exists())

    def test_saved_report_with_duplicate_evidence_ids_cannot_select_a_draft(self):
        report = json.loads(V2_REPORT.read_bytes())
        chosen = report["findings"][1]
        report["findings"].append(chosen)
        path = self.directory / "duplicates.json"
        path.write_text(json.dumps(report))
        result = self.export_draft(path, self.quote_probe(MULTI_CASES), "--finding", chosen["evidence_id"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("ambiguous", result.stderr)
        self.assertFalse(self.draft.exists())

    def test_v2_draft_rejects_a_mismatched_scenario_digest(self):
        report = json.loads(V2_REPORT.read_bytes())
        report["probe_sha256"] = "0" * 64
        path = self.directory / "stale.json"
        path.write_text(json.dumps(report))
        chosen = report["findings"][1]["evidence_id"]
        result = self.export_draft(path, self.quote_probe(MULTI_CASES), "--finding", chosen)
        self.assertEqual(result.returncode, 1)
        self.assertIn("probe", result.stderr)
        self.assertFalse(self.draft.exists())

    def branch_review(self, probe, choice, *options, answers="head\n"):
        expectation = ["--expect", choice] if choice else []
        return subprocess.run(
            [sys.executable, "-IB", str(REVIEW), "--repo", self.worktree, "--against", "main",
             "--head", "topic", "--probe", probe, "--probe-module", "checkout", "--output", self.output,
             *expectation, *options], input=answers, text=True, capture_output=True, env=self.env, timeout=30)

    def stock_branch(self):
        self.commit({"src/checkout.py": STOCK}, "Base")
        self.git("switch", "-qc", "topic")
        self.commit({"src/checkout.py": CHANGED_STOCK}, "Head")
        return self.quote_probe(MULTI_CASES)

    def test_exact_discovery_requires_commit_ids_even_for_annotated_tags(self):
        probe = self.stock_branch()
        self.git("tag", "-a", "release", "-m", "Release", "topic")
        tag = self.git("rev-parse", "release")
        result = subprocess.run(
            [sys.executable, "-IB", SCRIPT, "--repo", self.worktree, "--base", self.git("rev-parse", "main"),
             "--head", tag, "--probe", probe, "--probe-module", "checkout", "--output", self.output],
            env=self.env, capture_output=True, text=True, timeout=20)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("commit", result.stderr)
        self.assertFalse((self.output / "report.json").exists())

    def test_execution_directory_cannot_create_a_finding(self):
        probe = self.stock_branch()
        probe.write_text("""from pathlib import Path
import checkout
CASES = {"label": None}
def probe(value):
    return Path.cwd().name
""")
        for same_commit in (False, True):
            with self.subTest(same_commit=same_commit):
                if same_commit:
                    self.git("branch", "-f", "main", "topic")
                self.output = self.directory / f"review-{same_commit}"
                run = self.branch_review(probe, "base")
                report = json.loads((self.output / "replay/report.json").read_bytes())
                self.assertEqual(report["coverage"]["counts"], {"unchanged": 1})
                self.assertEqual(report["findings"], [])
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_local_git_replacement_cannot_mask_a_committed_change(self):
        probe = self.stock_branch()
        head = self.git("rev-parse", "topic")
        self.git("replace", "topic:src/checkout.py", "main:src/checkout.py")
        run = self.branch_review(probe, None)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        report = json.loads((self.output / "replay/report.json").read_bytes())
        self.assertEqual(report["head"]["sha"], head)
        self.assertEqual(report["status"], "observed_difference")
        self.assertIs(report["findings"][0]["head"]["returned"]["stock"], False)

    def test_report_only_review_lists_both_ids_and_outcomes_without_export(self):
        probe = self.stock_branch()
        run = self.branch_review(probe, None, "--max-findings", "2")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        report = json.loads((self.output / "replay/report.json").read_bytes())
        self.assertEqual(report["findings"], json.loads(V2_REPORT.read_bytes())["findings"])
        first, later = report["findings"]
        self.assertLess(run.stdout.index(first["evidence_id"]), run.stdout.index(later["evidence_id"]))
        self.assertIn('head: {"returned": {"stock": false}}', run.stdout)
        self.assertIn('head: {"raised": "TypeError"}', run.stdout)
        self.assertFalse((self.output / "test_undertow_regression.py").exists())
        self.assertFalse((self.output / "verification.json").exists())

    def test_review_verifies_only_the_later_exception_by_id_on_either_side(self):
        probe = self.stock_branch()
        chosen = json.loads(V2_REPORT.read_bytes())["findings"][1]["evidence_id"]
        for choice, error, base, head in (("base", "ValueError", "pass", "fail"),
                                          ("head", "TypeError", "fail", "pass")):
            with self.subTest(choice=choice):
                self.output = self.directory / choice
                run = self.branch_review(probe, choice, "--max-findings", "2", "--finding", chosen)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                record = json.loads((self.output / "verification.json").read_bytes())
                self.assertEqual((record["evidence_id"], record["expect"], record["verified"]), (chosen, choice, True))
                self.assertEqual((record["base"], record["head"]), (base, head))
                test = (self.output / "test_undertow_regression.py").read_text()
                self.assertIn("probe(-1)", test)
                self.assertIn(f"expected = {{'raised': '{error}'}}", test)
                self.assertNotIn("probe(1)", test)

    def test_interactive_review_chooses_a_finding_before_the_contract(self):
        probe = self.stock_branch()
        run = self.branch_review(probe, "ask", "--max-findings", "2", answers="0\n2\nhead\n")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertLess(run.stdout.index("Choose a finding"), run.stdout.index("Keep base"))
        record = json.loads((self.output / "verification.json").read_bytes())
        chosen = json.loads(V2_REPORT.read_bytes())["findings"][1]["evidence_id"]
        self.assertEqual((record["evidence_id"], record["base"], record["head"]), (chosen, "fail", "pass"))

    def test_scripted_export_requires_one_current_unambiguous_id(self):
        probe = self.stock_branch()
        first, later = [finding["evidence_id"] for finding in json.loads(V2_REPORT.read_bytes())["findings"]]
        for name, options in (("missing", ()), ("unknown", ("--finding", "0" * 64)),
                              ("multiple", ("--finding", first, "--finding", later)),
                              ("stale", ("--finding", later))):
            with self.subTest(name=name):
                if name == "stale":
                    probe.write_text(probe.read_text() + "# edited\n")
                self.output = self.directory / name
                run = self.branch_review(probe, "head", "--max-findings", "2", *options)
                self.assertNotEqual(run.returncode, 0, run.stdout)
                self.assertIn("--finding", run.stderr)
                self.assertFalse((self.output / "verification.json").exists())
                self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_invalid_finding_limit_stops_before_review(self):
        probe = self.stock_branch()
        for limit in ("0", "-1", "41", "1.5"):
            with self.subTest(limit=limit):
                run = self.branch_review(probe, "base", "--max-findings", limit)
                self.assertEqual(run.returncode, 2, run.stdout)
                self.assertIn("--max-findings", run.stderr)
                self.assertIn("between 1 and 40", run.stderr)
                self.assertFalse(self.output.exists())

    def test_named_case_reviews_the_merge_base_and_verifies_the_chosen_test(self):
        base = self.commit({"src/checkout.py": "def url(params):\n    return '/?a=1'\n"}, "Base")
        self.git("switch", "-qc", "topic")
        head = self.commit({"src/checkout.py": "def url(params):\n    return '/' if params == {} else '/?a=1'\n"},
                           "Clear the query")
        self.git("switch", "-q", "main")
        self.commit({"src/checkout.py": "def url(params):\n    return '/other'\n"}, "Independent change")
        probe = self.directory / "query.py"
        probe.write_text('from checkout import url\nCASES = {"unspecified": None, "empty params": {}}\n'
                         'def probe(params):\n    return url(params)\n')
        run = self.branch_review(probe, "ask")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Case: empty params\nInput: probe({})", run.stdout)
        report = json.loads((self.output / "replay/report.json").read_bytes())
        self.assertEqual(report["base"]["sha"], base)
        self.assertEqual(report["head"]["sha"], head)
        self.assertEqual(report["findings"][0]["input"], {})
        self.assertIn("probe({})", (self.output / "test_undertow_regression.py").read_text())
        verification = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual((verification["verified"], verification["base"], verification["head"]), (True, "fail", "pass"))
        self.assertEqual(self.git("branch", "--show-current"), "main")

    def test_rejects_invalid_named_cases(self):
        probe = self.directory / "probe.py"
        probe.write_text('CASES = {"empty": {}, "empty": []}\ndef probe(value):\n    return value\n')
        report = self.replay("x = 1", "x = 2", "unavailable", exit_code=1, probe=(probe, "checkout"))
        self.assertIn("unique", report["notes"][0])
        self.assertEqual(report["cases"], [])
        self.assertEqual(report["coverage"]["attempted"], 0)
        self.assertIsNone(report["coverage"]["percentage"])
        summary = (self.output / "summary.md").read_text()
        self.assertIn("Coverage unavailable", summary)
        self.assertNotIn("%", summary)

    def test_existing_numeric_probe_can_keep_its_own_cases_lookup(self):
        probe = self.directory / "probe.py"
        probe.write_text("from checkout import quote\nCASES = {1: 'empty'}\n"
                         "def probe(value: int):\n    return quote(CASES.get(value))\n")
        report = self.replay("def quote(value):\n    return value\n",
                             "def quote(value):\n    return value and 'changed'\n",
                             "observed_difference", probe=(probe, "checkout"))
        self.assertEqual(report["findings"][0]["input"], "1")

    def test_review_verifies_a_return_becoming_an_exception(self):
        self.commit({"checkout.py": "def quote(value):\n    return 10\n"}, "Base")
        self.git("switch", "-qc", "topic")
        self.commit({"checkout.py": "def quote(value):\n    raise ValueError('invalid')\n"}, "Reject")
        probe = self.directory / "probe.py"
        probe.write_text("from checkout import quote\ndef probe(value: int):\n    return quote(value)\n")
        run = self.branch_review(probe, "base")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("pytest: base pass · head fail", run.stdout)
        self.assertIn("Partial coverage", run.stdout)
        self.assertIn("1 of 1 attempted cases comparable (100%) · 6 planned", run.stdout)
        self.assertIn("5 not evaluated", run.stdout)
        self.assertIn("#1–#5", run.stdout)
        self.assertIn("limit", run.stdout)

    def test_verification_uses_the_observation_before_teardown(self):
        probe = self.stock_branch()
        for observed, after, verified in ((0, False, False), (False, 0, True)):
            with self.subTest(observed=observed):
                self.output = self.directory / f"review-{observed}"
                probe.write_text(f"""from checkout import quote
CASES = {{"sold": 1}}
cart = {{"items": [False]}}

def probe(value):
    return cart if quote(value)["stock"] is False else {{"items": [1]}}

def setup_function():
    cart["items"][0] = {observed!r}

def teardown_function():
    cart["items"][0] = {after!r}
""")
                run = self.branch_review(probe, "base")
                self.assertEqual(run.returncode, 0 if verified else 1, run.stdout + run.stderr)
                record = json.loads((self.output / "verification.json").read_bytes())
                self.assertIs(record["verified"], verified)
                self.assertEqual(record["head"], "fail" if verified else "unavailable")
                self.assertEqual((self.output / "test_undertow_regression.py").exists(), verified)

    def test_verification_rejects_a_draft_changed_during_pytest(self):
        probe = self.stock_branch()
        with probe.open("a") as source:
            source.write("""
def teardown_function():
    from pathlib import Path
    if quote(1)["stock"] is False:
        Path(__file__).write_text("# rewritten during teardown")
""")
        run = self.branch_review(probe, "base")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("pytest: base pass · head unavailable", run.stdout)
        self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_verification_rejects_an_unrelated_failure_under_pytest(self):
        self.commit({"checkout.py": "def quote(value):\n    return value\n"}, "Base")
        self.git("switch", "-qc", "topic")
        self.commit({"checkout.py": "import sys\ndef quote(value):\n"
                     "    if 'pytest' in sys.modules:\n        raise AssertionError('unrelated')\n"
                     "    return value + 1\n"}, "Head")
        probe = self.directory / "probe.py"
        probe.write_text("from checkout import quote\ndef probe(value: int):\n    return quote(value)\n")
        run = self.branch_review(probe, "base")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("pytest: base pass · head unavailable", run.stdout)
        self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def replay(self, before, after, expected_status, exit_code=0, probe=None, path="src/checkout.py", options=()):
        self.comparison({path: before}, {path: after})
        command = [sys.executable, "-IB", str(SCRIPT), "--repo", str(self.bare), "--base", self.base,
                   "--head", self.head, "--output", str(self.output), *options]
        if probe:
            probe_path, module = probe
            command.extend(["--probe", str(probe_path), "--probe-module", module])
        result = subprocess.run(command, env=self.env, text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        report = self.read_report()
        self.assertEqual(report["status"], expected_status, report)
        return report

    def quote_probe(self, cases):
        probe = self.directory / "probe.py"
        probe.write_text(f"from checkout import quote\nCASES = {cases!r}\n\ndef probe(value):\n    return quote(value)\n")
        return probe

    def test_two_confirmed_findings_match_the_v2_report_in_case_order(self):
        probe = self.quote_probe(MULTI_CASES)
        report = self.replay(STOCK, CHANGED_STOCK, "observed_difference", probe=(probe, "checkout"),
                             options=("--max-findings", "2"))
        self.assertEqual(report, json.loads(V2_REPORT.read_bytes()))
        first, later = report["findings"]
        summary = (self.output / "summary.md").read_text()
        self.assertIn("2 confirmed differences", summary)
        self.assertLess(summary.index(first["evidence_id"]), summary.index(later["evidence_id"]))
        self.assertIn("probe(1)", summary)
        self.assertIn("probe(-1)", summary)

    def test_direct_discovery_restarts_the_finding_limit_for_each_target(self):
        before = "def a(x: int): return x\ndef b(x: int): return x\n"
        report = self.replay(before, before.replace("return x", "return x + 1"), "observed_difference",
                             options=("--max-findings", "2"))
        self.assertEqual([(f["target"], f["input"]) for f in report["findings"]],
                         [("src/checkout.py::a", "0"), ("src/checkout.py::a", "1"),
                          ("src/checkout.py::b", "0"), ("src/checkout.py::b", "1")])
        self.assertEqual(report["coverage"]["counts"], {"confirmed_difference": 4, "not_evaluated": 8})

    def test_exception_type_change_is_a_comparable_finding(self):
        probe = self.quote_probe({"normal": 1, "invalid": -1})
        report = self.replay(QUOTE, QUOTE.replace("ValueError", "TypeError"), "observed_difference",
                             probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual((finding["case"], finding["input"], finding["base"], finding["head"]),
                         ("invalid", -1, {"raised": "ValueError"}, {"raised": "TypeError"}))
        coverage = report["coverage"]
        self.assertEqual((coverage["attempted"], coverage["comparable"], coverage["percentage"]), (2, 2, 100))
        self.assertEqual(coverage["counts"], {"unchanged": 1, "confirmed_difference": 1})
        normal, invalid = report["cases"]
        self.assertEqual((normal["case"], normal["disposition"]), ("normal", "unchanged"))
        self.assertEqual((invalid["case"], invalid["disposition"]), ("invalid", "confirmed_difference"))
        summary = (self.output / "summary.md").read_text()
        self.assertIn("Complete coverage", summary)
        self.assertIn("2 of 2 attempted cases comparable (100%)", summary)
        self.assertIn("normal", summary)
        self.assertIn("invalid", summary)
        self.assertIn("ValueError", summary)
        self.assertIn("TypeError", summary)

    def test_exception_message_change_is_unchanged(self):
        probe = self.quote_probe({"invalid": -1})
        report = self.replay(QUOTE, QUOTE.replace("invalid quantity", "negative quantity"),
                             "no_observed_difference", probe=(probe, "checkout"))
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1})
        self.assertEqual(report["coverage"]["percentage"], 100)

    def test_exception_becoming_a_return_keeps_both_observations(self):
        probe = self.quote_probe({"invalid": -1})
        report = self.replay(QUOTE, "def quote(value): return False", "observed_difference",
                             probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual(finding["base"], {"raised": "ValueError"})
        self.assertIs(finding["head"]["returned"], False)

    def test_exception_names_with_a_long_common_prefix_stay_distinct(self):
        prefix = "InvalidQuantity" * 6
        before = f"class {prefix}Error(Exception): pass\ndef quote(value): raise {prefix}Error"
        probe = self.quote_probe({"invalid": -1})
        report = self.replay(before, before.replace("Error", "Failure"), "observed_difference",
                             probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual(finding["base"], {"raised": prefix + "Error"})
        self.assertEqual(finding["head"], {"raised": prefix + "Failure"})

    def test_unencodable_integer_does_not_lose_other_cases(self):
        probe = self.quote_probe({"normal": 0, "huge": 1})
        report = self.replay("def quote(value): return 1", "def quote(value): return 10**5000 if value else 1",
                             "no_observed_difference", probe=(probe, "checkout"))
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1, "unsupported": 1})

    def test_marker_from_an_earlier_case_cannot_confirm_a_difference(self):
        probe = self.quote_probe({"write": "A", "read": "B"})
        report = self.replay(MARKER, MARKER.replace("return 1", "return 2"), "unavailable",
                             exit_code=1, probe=(probe, "checkout"))
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1, "unconfirmed": 1})
        self.assertEqual(report["coverage"]["percentage"], 50)
        self.assertIn("did not reproduce", report["cases"][1]["reason"])

    def test_rejected_marker_change_does_not_hide_a_later_finding(self):
        probe = self.quote_probe({"write": "A", "read": "B", "independent": "C"})
        after = MARKER.replace("return 1", "return 2").replace("return 3", "return 4")
        report = self.replay(MARKER, after, "observed_difference", probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual((finding["case"], finding["base"], finding["head"]),
                         ("independent", {"returned": 3}, {"returned": 4}))
        self.assertEqual([case["disposition"] for case in report["cases"]],
                         ["unchanged", "unconfirmed", "confirmed_difference"])
        self.assertIn("did not reproduce", report["cases"][1]["reason"])
        self.assertEqual((report["coverage"]["attempted"], report["coverage"]["comparable"]), (3, 2))

    def test_rejected_input_between_findings_does_not_consume_a_slot(self):
        probe = self.quote_probe({"first": "C", "write": "A", "read": "B", "second": "C", "later": "D"})
        after = MARKER.replace("return 1", "return 2").replace("return 3", "return 4")
        report = self.replay(MARKER, after, "observed_difference", probe=(probe, "checkout"),
                             options=("--max-findings", "2"))
        first, second = report["findings"]
        self.assertEqual((first["case"], second["case"]), ("first", "second"))
        self.assertNotEqual(first["evidence_id"], second["evidence_id"])
        self.assertEqual(report["coverage"]["counts"],
                         {"confirmed_difference": 2, "unchanged": 1, "unconfirmed": 1, "not_evaluated": 1})
        self.assertEqual(report["coverage"]["percentage"], 75)
        self.assertIn("did not reproduce", report["cases"][2]["reason"])
        self.assertIn("limit", report["cases"][4]["reason"])

    def test_repeat_batches_and_targets_start_without_previous_files(self):
        before = """from pathlib import Path
marker = Path("marker")
previous = marker.exists()

def first(value: int):
    marker.touch()
    return previous

def second(value: int):
    return marker.exists()
"""
        after = before.replace("return previous", "return False").replace("return marker.exists()", "return False")
        scratch = self.directory / "scratch"
        scratch.mkdir()
        self.env["TMPDIR"] = str(scratch)
        report = self.replay(before, after, "no_observed_difference")
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 12})
        self.assertEqual(list(scratch.iterdir()), [])

    def test_worker_timeout_cleans_up_its_snapshot(self):
        scratch = self.directory / "scratch"
        scratch.mkdir()
        self.env["TMPDIR"] = str(scratch)
        before = """from pathlib import Path
import time

def quote(value: int):
    Path("marker").touch()
    time.sleep(60)
"""
        report = self.replay(before, "def quote(value: int): return value", "unavailable", exit_code=1)
        self.assertIn("time limit", report["cases"][0]["reason"])
        self.assertEqual(report["coverage"]["counts"], {"unavailable": 6})
        self.assertEqual(list(scratch.iterdir()), [])

    def test_repeats_do_not_share_files_beside_the_probe(self):
        probe = self.directory / "probe.py"
        probe.write_text("""from pathlib import Path
from checkout import quote
CASES = {"read": 1}

def probe(value):
    marker = Path(__file__).with_name("marker")
    previous = marker.exists()
    marker.touch()
    return quote(previous)
""")
        report = self.replay("def quote(previous): return previous", "def quote(previous): return False",
                             "no_observed_difference", probe=(probe, "checkout"))
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1})
        self.assertFalse((self.directory / "marker").exists())

    def test_verification_starts_with_fresh_files_and_preserves_the_worktree(self):
        self.commit({"checkout.py": QUOTE}, "Base")
        self.git("switch", "-qc", "topic")
        head = self.commit({"checkout.py": QUOTE.replace("ValueError", "TypeError")}, "Head")
        (self.worktree / "checkout.py").write_text("# local edit\n")
        (self.worktree / "marker").write_text("local data")
        probe = self.directory / "probe.py"
        probe.write_text("""from pathlib import Path
from checkout import quote
CASES = {"invalid": -1}

def probe(value):
    Path("marker").touch(exist_ok=False)
    Path(__file__).with_name("marker").touch(exist_ok=False)
    return quote(value)
""")
        run = self.branch_review(probe, "base")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("pytest: base pass · head fail", run.stdout)
        self.assertEqual(self.git("branch", "--show-current"), "topic")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual((self.worktree / "checkout.py").read_text(), "# local edit\n")
        self.assertEqual((self.worktree / "marker").read_text(), "local data")

    def test_missing_lazy_dependency_is_not_an_exception_contract(self):
        probe = self.quote_probe({"invalid": -1})
        after = QUOTE.replace('raise ValueError("invalid quantity")', 'import nonexistent_fixture')
        report = self.replay(QUOTE, after, "unavailable", exit_code=1, probe=(probe, "checkout"))
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["coverage"]["counts"], {"unavailable": 1})
        self.assertIn("head", report["cases"][0]["reason"])

    def test_pytest_setup_failure_cannot_verify_an_exception_finding(self):
        self.commit({"checkout.py": QUOTE}, "Base")
        self.git("switch", "-qc", "topic")
        after = QUOTE.replace("ValueError", "TypeError")
        self.commit({"checkout.py": after}, "Head")
        probe = self.quote_probe({"invalid": -1})
        with probe.open("a") as source:
            source.write("\ndef setup_function():\n    raise TypeError('failed setup')\n")
        run = self.branch_review(probe, "base")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("pytest: base unavailable · head unavailable", run.stdout)
        self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_verification_rejects_an_import_failure_with_the_recorded_class_name(self):
        self.commit({"checkout.py": QUOTE}, "Base")
        self.git("switch", "-qc", "topic")
        after = """import sys

class LookupFailure(Exception): pass
class Plugin:
    class LookupFailure(ImportError): pass

def quote(value):
    if "pytest" in sys.modules:
        raise Plugin.LookupFailure
    raise LookupFailure
"""
        self.commit({"checkout.py": after}, "Head")
        run = self.branch_review(self.quote_probe({"invalid": -1}), "base")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("pytest: base pass · head unavailable", run.stdout)
        self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_duplicate_values_keep_their_names_and_count_once_per_case(self):
        probe = self.quote_probe({"first": 1, "again": 1, "changed": 2})
        report = self.replay("def quote(value): return value", "def quote(value): return min(1, value)",
                             "observed_difference", probe=(probe, "checkout"))
        self.assertEqual([(case["case"], case["disposition"]) for case in report["cases"]],
                         [("first", "unchanged"), ("again", "unchanged"), ("changed", "confirmed_difference")])
        coverage = report["coverage"]
        self.assertEqual((coverage["planned"], coverage["attempted"], coverage["comparable"]), (3, 3, 3))

    def test_null_is_comparable_but_an_unsupported_return_is_explained(self):
        probe = self.quote_probe({"null": 0, "opaque": 1})
        report = self.replay("def quote(value): return None", "def quote(value): return object() if value else None",
                             "no_observed_difference", probe=(probe, "checkout"))
        null, opaque = report["cases"]
        self.assertEqual(null["disposition"], "unchanged")
        self.assertEqual(opaque["disposition"], "unsupported")
        self.assertIn("head", opaque["reason"])
        self.assertIn("unsupported", opaque["reason"])
        self.assertEqual((report["coverage"]["comparable"], report["coverage"]["attempted"]), (1, 2))

    def test_repeat_disagreement_identifies_the_unstable_revision(self):
        report = self.replay("def quote(value: int): return 1", f"""from pathlib import Path
flag = Path({str(self.directory / "repeat")!r})
repeat = flag.exists()
flag.touch()

def quote(value: int): return repeat
""", "unavailable", exit_code=1)
        self.assertEqual(report["coverage"]["comparable"], 0)
        for case in report["cases"]:
            self.assertEqual(case["disposition"], "unstable")
            self.assertIn("head", case["reason"])
            self.assertIn("repeat", case["reason"])

    def test_first_finding_limit_separates_remaining_cases_from_attempts(self):
        probe = self.quote_probe({"opaque": 0, "changed": 1, "later": 2})
        report = self.replay("def quote(value): return value", "def quote(value): return 3 if value else object()",
                             "observed_difference", probe=(probe, "checkout"))
        self.assertEqual([case["disposition"] for case in report["cases"]],
                         ["unsupported", "confirmed_difference", "not_evaluated"])
        self.assertIn("limit", report["cases"][2]["reason"])
        coverage = report["coverage"]
        self.assertEqual((coverage["planned"], coverage["attempted"], coverage["comparable"]), (3, 2, 1))
        self.assertEqual(coverage["counts"], {"unsupported": 1, "confirmed_difference": 1, "not_evaluated": 1})
        self.assertEqual(coverage["percentage"], 50)

    def test_failed_batch_gives_no_coverage_estimate_or_claim_of_execution(self):
        probe = self.quote_probe({"first": 1, "later": 2})
        report = self.replay("def quote(value): raise SystemExit", "def quote(value): return 1",
                             "unavailable", exit_code=1, probe=(probe, "checkout"))
        coverage = report["coverage"]
        self.assertEqual((coverage["planned"], coverage["attempted"], coverage["percentage"]), (2, 0, None))
        self.assertEqual(coverage["counts"], {"unavailable": 2})
        self.assertEqual([case["case"] for case in report["cases"]], ["first", "later"])
        for case in report["cases"]:
            self.assertIn("base", case["reason"])
            self.assertIn("batch", case["reason"])

    def test_failed_confirmation_keeps_the_attempt_and_its_reason(self):
        probe = self.quote_probe({"first": 1, "candidate": 2})
        report = self.replay("def quote(value): return 1", """seen = []
def quote(value):
    if value == 2 and not seen:
        raise SystemExit
    seen.append(value)
    return value
""", "unavailable", exit_code=1, probe=(probe, "checkout"))
        self.assertEqual(report["coverage"]["attempted"], 2)
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1, "unconfirmed": 1})
        self.assertIn("head", report["cases"][1]["reason"])

    def test_branch_review_verifies_either_exception_contract(self):
        self.commit({"src/checkout.py": QUOTE}, "Base")
        self.git("switch", "-qc", "topic")
        self.commit({"src/checkout.py": QUOTE.replace("ValueError", "TypeError")}, "Head")
        probe = self.quote_probe({"normal": 1, "invalid": -1})
        for choice, base, head in (("base", "pass", "fail"), ("head", "fail", "pass")):
            with self.subTest(choice=choice):
                self.output = self.directory / choice
                run = self.branch_review(probe, choice)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn("2 of 2 attempted cases comparable (100%)", run.stdout)
                self.assertIn("Case: invalid\nInput: probe(-1)", run.stdout)
                self.assertIn('base: {"raised": "ValueError"}', run.stdout)
                self.assertIn('head: {"raised": "TypeError"}', run.stdout)
                record = json.loads((self.output / "verification.json").read_bytes())
                self.assertEqual((record["verified"], record["base"], record["head"]), (True, base, head))
                self.assertTrue((self.output / "test_undertow_regression.py").is_file())

    def test_generated_float_invocation_displays_the_runtime_type(self):
        report = self.replay("def quote(value: float): return value", "def quote(value: float): return False",
                             "observed_difference")
        finding, = report["findings"]
        self.assertEqual((finding["type"], finding["input"]), ("float", "0"))
        self.assertIsInstance(finding["base"]["returned"], float)
        self.assertIs(finding["head"]["returned"], False)
        summary = (self.output / "summary.md").read_text()
        self.assertIn("quote(0.0)", summary)
        self.assertIn("Partial coverage", summary)
        self.assertIn("5 not evaluated", summary)

    def test_discovers_a_rounding_difference_without_tests_or_pytest(self):
        after = ROUNDING.replace("sum((price * RATE).quantize(CENT, rounding=ROUND_HALF_UP) for price in prices)",
                                 "(subtotal * RATE).quantize(CENT, rounding=ROUND_HALF_UP)")
        report = self.replay(ROUNDING, after, "observed_difference")
        finding, = report["findings"]
        self.assertEqual(finding["target"], "src/checkout.py::quote")
        self.assertEqual(finding["input"], ["1.05", "1.05"])
        self.assertEqual(finding["base"]["returned"], {"discount": "0.22", "amount_due": "1.88"})
        self.assertEqual(finding["head"]["returned"], {"discount": "0.21", "amount_due": "1.89"})

    def test_behavior_preserving_refactor_produces_no_finding(self):
        report = self.replay("def quote(value: int):\n    return value + 1\n",
                             "def quote(value: int):\n    return 1 + value\n", "no_observed_difference")
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 6})
        self.assertIn("Complete coverage", (self.output / "summary.md").read_text())

    def test_new_exception_and_import_failure_are_different_outcomes(self):
        report = self.replay("def quote(value: int):\n    return value\n",
                             "def quote(value: int):\n    if value == 500:\n        raise ValueError\n    return value\n",
                             "observed_difference")
        finding, = report["findings"]
        self.assertEqual((finding["input"], finding["base"], finding["head"]),
                         ("500", {"returned": 500}, {"raised": "ValueError"}))

    def test_import_failure_is_unavailable(self):
        report = self.replay("def quote(value: int):\n    return value\n",
                             "import nonexistent_fixture\ndef quote(value: int):\n    return value + 1\n",
                             "unavailable", exit_code=1)
        self.assertIn("head: the module could not be loaded", report["notes"][0])

    def test_probe_rejects_modules_outside_the_snapshot(self):
        probe = self.directory / "probe.py"
        probe.write_text("from statistics import mean\n"
                         "def probe(values: list[int]):\n    return mean(values)\n", encoding="utf-8")
        report = self.replay("def mean(values):\n    return 1\n", "def mean(values):\n    return 2\n",
                             "unavailable", exit_code=1, probe=(probe, "statistics"),
                             path="lib/statistics.py")
        self.assertEqual(report["findings"], [])
        self.assertIn("base: probe module 'statistics' was not loaded from the Git snapshot", report["notes"][0])

    def test_probe_continues_past_a_difference_that_needs_prior_inputs(self):
        probe = self.directory / "probe.py"
        probe.write_text("from checkout import quote\n"
                         "def probe(value: int):\n    return quote(value)\n", encoding="utf-8")
        before = "def quote(value):\n    return value\n"
        after = """seen = False

def quote(value):
    global seen
    previous = seen
    seen = True
    if value == 1 and previous:
        return 100
    if value == 2:
        return 200
    return value
"""
        report = self.replay(before, after, "observed_difference", probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual((finding["input"], finding["base"], finding["head"]),
                         ("2", {"returned": 2}, {"returned": 200}))
        candidate = report["cases"][1]
        self.assertEqual((candidate["index"], candidate["disposition"]), (1, "unconfirmed"))
        self.assertIn("did not reproduce", candidate["reason"])

    def test_probe_finding_exports_the_reviewed_outcome(self):
        probe = self.directory / "probe.py"
        probe.write_text("def probe(values: list[int]):\n"
                         "    from checkout import Checkout\n    return Checkout().quote(values)\n",
                         encoding="utf-8")
        before = "class Checkout:\n    def quote(self, values):\n        return sum(values)\n"
        report = self.replay(before, before.replace("sum(values)", "sum(values) + 1"),
                             "observed_difference", probe=(probe, "checkout"))
        finding, = report["findings"]
        self.assertEqual(report["probe_modules"], ["checkout"])
        self.assertEqual((finding["input"], finding["base"], finding["head"]),
                         (["1"], {"returned": 1}, {"returned": 2}))
        draft = self.directory / "test_probe.py"
        command = [sys.executable, "-IB", str(EXPORT), "--report", str(self.output / "report.json"),
                   "--probe", str(probe), "--expect", "base", "--output", str(draft)]
        subprocess.run(command, env=self.env, check=True, timeout=20)
        for revision, expected_exit in ((self.base, 0), (self.head, 1)):
            self.git("checkout", "--quiet", "--detach", revision)
            result = subprocess.run(
                [sys.executable, "-B", "-c", "import runpy, sys; runpy.run_path(sys.argv[1])['test_undertow_regression']()",
                 str(draft)], env={**self.env, "PYTHONPATH": str(self.worktree / "src")},
                capture_output=True, cwd=self.worktree, timeout=20, text=True)
            self.assertEqual(result.returncode, expected_exit, result.stderr)
            if expected_exit:
                self.assertIn("AssertionError", result.stderr)

        with probe.open("a", encoding="utf-8") as file:
            file.write("# changed since the finding\n")
        result = subprocess.run([*command[:-1], str(self.directory / "wrong.py")], env=self.env,
                                capture_output=True, timeout=20, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("differs from the one that produced this finding", result.stderr)
