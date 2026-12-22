"""Run undertow try with no arguments, as a person or an agent would after a change."""

import json
import os
from pathlib import Path
import sys
import unittest
import venv

from trial_project import ROOT, TrialProject

FEED = """import json


def inventory_response(on_hand, reserved):
    available = max(on_hand - reserved, 0)
    return json.dumps({"available": available})
"""
BOOLEAN_FEED = FEED.replace("available = max(on_hand - reserved, 0)",
                            "available = on_hand > reserved and on_hand - reserved")
FEED_TEST = """import json
from feed import inventory_response


def test_available_stock():
    assert json.loads(inventory_response(8, 3)) == {"available": 5}


def test_never_negative():
    assert json.loads(inventory_response(2, 3)) == {"available": 0}
"""

HATCH = '[tool.hatch.build.hooks.vcs]\nversion-file = "src/shop/_version.py"\n'
# This package cannot be imported from a clean checkout, because its build writes _version.py and Git ignores it.
GENERATED = {"pyproject.toml": HATCH, ".gitignore": "_version.py\nlocal.py\n",
             "src/shop/__init__.py": "from ._version import version\n\n\ndef release():\n    return version\n\n\n"
                                     "def fee(amount):\n    return 0 if amount >= 100 else 5\n",
             "tests/test_shop.py": "from pathlib import Path\nimport shop\n\n\ndef test_fee():\n"
                                   "    assert shop.fee(100) in (0, 5) and shop.release()\n\n\n"
                                   "def test_private_file():\n"
                                   "    assert not Path(shop.__file__).with_name('local.py').exists()\n"}


class Try(TrialProject):
    def test_finds_a_change_the_projects_own_tests_miss(self):
        base = self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST})
        head = self.commit({"feed.py": BOOLEAN_FEED})

        output = self.undertow()

        self.assertIn("your tests still pass", output)
        self.assertIn("feed.inventory_response(2, 3)", output)
        self.assertIn("""before  '{"available": 0}'""", output)
        self.assertIn("""after   '{"available": false}'""", output)
        self.assertNotIn("inventory_response(8, 3)", output)
        report = self.report()
        self.assertEqual((report["base"]["sha"], report["head"]["sha"]), (base, head))

    def test_runs_tests_added_by_the_change_against_the_old_code(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        old = "from shop import fee\n\n\ndef test_small_order():\n    assert fee(20) == 5\n"
        self.commit({"shop.py": shop, "tests/test_shop.py": old})
        self.commit({"shop.py": shop.replace(">=", ">"),
                     "tests/test_shop.py": old + "\n\ndef test_threshold():\n    assert fee(100) == 5\n"})

        output = self.undertow()

        self.assertIn("covered by tests in this change", output)
        self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", output)
        self.assertNotIn("your tests still pass", output)

    def test_separates_a_change_that_an_existing_test_catches(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        test = "from shop import fee\n\n\ndef test_threshold():\n    assert fee(100) == 0\n"
        self.commit({"shop.py": shop, "test_shop.py": test})
        # The change edits the test that would have failed.
        self.commit({"shop.py": shop.replace(">=", ">"), "test_shop.py": test.replace("== 0", "== 5")})

        output = self.undertow()

        self.assertIn("an existing test now fails", output)
        self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", output)
        self.assertEqual(output.count("shop.fee(100)"), 1)

    def test_a_new_optional_parameter_does_not_hide_a_changed_result(self):
        test = ("from shop import Cart\n\n\ndef test_total():\n"
                "    assert Cart(2).total(10)\n    assert Cart(2).label == 'two'\n")
        shop = ("class Cart:\n    def __init__(self, size):\n        self.size = size\n\n"
                "    def total(self, price, tax=0):\n        return self.size * price + tax\n\n"
                "    @property\n    def label(self):\n        return 'two'\n")
        self.commit({"src/shop.py": shop, "tests/test_shop.py": test})
        self.commit({"src/shop.py": shop.replace("tax=0)", "tax=1, *, rounded=True)")
                     .replace("return 'two'", "return Same()")
                     + "\n\nclass Same(str):\n    def __eq__(self, other):\n        return True\n\n"
                       "    def __getattr__(self, name):\n        return None\n\n"
                       "    def __repr__(self):\n        return 'Same()'\n"})

        output = self.undertow()

        self.assertIn("shop.Cart.total(10)\n     before  20\n     after   21\n", output)
        self.assertIn("shop.Cart.label\n     before  'two'\n     after   Same()\n", output)
        self.assertNotIn("__eq__", output)

    def test_names_changed_code_that_no_test_ran(self):
        shop = "def fee(amount):\n    return 5\n\n\nclass Cart:\n    def total(self):\n        return 1\n"
        self.commit({"shop.py": shop, "test_shop.py": "from shop import fee\n\n\ndef test_fee():\n    assert fee(1) == 5\n"})
        self.commit({"shop.py": shop.replace("return 5", "return 4 + 1").replace("return 1", "return 2")})

        output = self.undertow()

        self.assertIn("Changed, but no test reached it", output)
        self.assertIn("shop.Cart.total", output)
        self.assertNotIn("shop.fee", output)
        self.assertIn("No difference in the 1 call your tests make.", output)

    def test_reports_existing_tests_that_stop_working(self):
        shop = "class Cart:\n    size = 1\n\n\ndef fee():\n    return 5\n"
        self.commit({"shop.py": shop,
                     "test_cart.py": "from shop import Cart\n\n\ndef test_size():\n    assert Cart.size == 1\n",
                     "test_fee.py": "from shop import fee\n\n\ndef test_fee():\n    assert fee() == 5\n"})
        # The tests are deleted along with the behavior they protected.
        self.commit({"shop.py": "class Cart:\n    size = 2\n", "test_cart.py": None, "test_fee.py": None})

        output = self.undertow()

        self.assertIn("Existing tests that no longer pass", output)
        self.assertIn("test_cart.py::test_size", output)
        self.assertRegex(output, r"test_fee.py .*cannot import name 'fee'")

    def test_names_tests_that_fail_on_both_versions(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n\n\ndef tax():\n    return 1\n"
        self.commit({"shop.py": shop,
                     "test_tax.py": "from shop import tax\n\n\ndef test_tax():\n    assert tax() == 1\n",
                     "test_fee.py": "import missing_package\nfrom shop import fee\n\n\ndef test_fee():\n    fee(100)\n"})
        self.commit({"shop.py": shop.replace(">=", ">"),
                     "test_new.py": "import missing_package\n\n\ndef test_new():\n    pass\n"})

        output = self.undertow()

        self.assertIn("Tests that fail on both versions, so they can hide a change", output)
        self.assertIn("test_fee.py  ModuleNotFoundError: No module named 'missing_package'", output)
        self.assertIn("test_new.py  ModuleNotFoundError", output)
        self.assertIn("No difference in the 1 call", output)
        self.assertEqual([item["test"] for item in self.report()["failing"]], ["test_fee.py", "test_new.py"])

    def change_fee(self):
        return self.commit({"src/shop/__init__.py": GENERATED["src/shop/__init__.py"].replace(">=", ">")})

    def test_uses_one_copy_of_a_generated_version_file_for_both_versions(self):
        self.commit(GENERATED)
        self.change_fee()
        # Building the project leaves the first file behind. The second one is private and nothing declares it.
        self.write({"src/shop/_version.py": "version = '1.dev1'\n", "src/shop/local.py": "TOKEN = 'private'\n"})
        before = self.state()

        output = self.undertow()

        self.assertIn("src/shop/_version.py is generated and not committed. Both versions use the copy in your "
                      "working tree.", output)
        self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", output)
        self.assertIn("2 calls compared · 1 same · 1 changed", output)
        report = self.report()
        self.assertEqual(report["version_files"], {"shared": ["src/shop/_version.py"], "missing": []})
        self.assertEqual(report["failing"], [])
        self.assertEqual(self.state(), before)

    def test_reads_each_way_to_declare_a_version_file(self):
        self.commit({**GENERATED, "pyproject.toml": ""})
        self.change_fee()
        self.write({"src/shop/_version.py": "version = '1.dev1'\n"})
        for declaration in ('[tool.hatch.build.targets.wheel.hooks.vcs]\nversion-file = "src/shop/_version.py"\n',
                            '[tool.setuptools_scm]\nversion_file = "src/shop/_version.py"\n',
                            '[tool.setuptools_scm]\nwrite_to = "src/shop/_version.py"\n'):
            with self.subTest(declaration):
                # One of the two commits is enough, because both need the file.
                self.write({"pyproject.toml": declaration})
                self.git("commit", "--quiet", "--all", "--amend", "-m", "Change")

                self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", self.undertow())

    def test_explains_how_to_create_a_missing_version_file(self):
        self.commit(GENERATED)
        self.change_fee()

        output = self.undertow(code=1)

        self.assertIn("ModuleNotFoundError: No module named 'shop._version'", output)
        self.assertIn("src/shop/_version.py does not exist. Your build tool writes it and no commit contains it. "
                      "Install the project from this folder, for example with uv sync or pip install --editable ., "
                      "then run undertow try again.", output)
        self.assertEqual(self.report()["version_files"], {"shared": [], "missing": ["src/shop/_version.py"]})

    def test_copies_only_a_python_file_inside_the_project(self):
        outside = self.work / "outside.py"
        outside.write_text("version = 'outside'\n")
        self.commit(GENERATED)
        self.change_fee()
        self.write({".env": "TOKEN=private\n", "src/shop/_version.py": ""})
        (self.repo / "src/shop/_version.py").unlink()
        (self.repo / "src/shop/_version.py").symlink_to(outside)
        for name in (".env", "../outside.py", str(outside), "src/shop/_version.py"):
            with self.subTest(name):
                self.write({"pyproject.toml": HATCH.replace("src/shop/_version.py", name)})
                self.git("commit", "--quiet", "--all", "--amend", "-m", "Change")

                self.assertIn("No test ran on both commits", self.undertow(code=1))

                latest = max((self.repo / ".undertow").glob("try-*/report.json"), key=lambda path: path.stat().st_mtime_ns)
                self.assertEqual(json.loads(latest.read_text())["version_files"]["shared"], [])

    def test_never_adds_a_version_file_that_differs_from_a_committed_one(self):
        project = {name: content for name, content in GENERATED.items() if name != ".gitignore"}
        self.commit({**project, "src/shop/_version.py": "version = '1'\n"})
        self.commit({".gitignore": GENERATED[".gitignore"], "src/shop/_version.py": None})
        self.write({"src/shop/_version.py": "version = '2.dev1'\n"})

        output = self.undertow()

        self.assertNotIn("'2.dev1'", output)
        self.assertEqual(self.report()["version_files"]["shared"], [])
        self.assertRegex(output, r"no longer pass\n\n  tests/test_shop.py  ModuleNotFoundError")

    def test_shares_a_version_file_that_git_does_not_ignore(self):
        self.commit({**GENERATED, ".gitignore": ""})
        self.write({"src/shop/_version.py": "version = '1.dev1'\n",
                    "src/shop/__init__.py": GENERATED["src/shop/__init__.py"].replace(">=", ">")})

        output = self.undertow()

        self.assertIn("Uncommitted work is included", output)
        self.assertIn("2 calls compared · 1 same · 1 changed", output)

    def test_gives_the_reason_when_pytest_cannot_start(self):
        shop = "def fee(amount):\n    return 5\n"
        self.commit({"shop.py": shop, "tests/conftest.py": "import missing_package\n",
                     "tests/test_shop.py": "from shop import fee\n\n\ndef test_fee():\n    assert fee(1)\n"})
        self.commit({"shop.py": shop.replace("5", "6")})

        output = self.undertow(code=1)

        self.assertIn("tests/conftest.py  ModuleNotFoundError: No module named 'missing_package'", output)

        self.commit({"tests/conftest.py": "", "pytest.ini": "[pytest]\naddopts = --unknown-option\n"})
        self.commit({"shop.py": shop})
        self.assertIn("unrecognized arguments: --unknown-option", self.undertow(code=1))

    def test_confirms_a_difference_when_the_test_folder_has_its_own_pytest_configuration(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        self.commit({"shop.py": shop, "tests/pytest.ini": "[pytest]\n",
                     "tests/test_shop.py": "from shop import fee\n\n\ndef test_fee():\n    assert fee(100) in (0, 5)\n"})
        self.commit({"shop.py": shop.replace(">=", ">")})

        output = self.undertow()

        self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", output)
        self.assertNotIn("varied between runs", output)

    def test_groups_repeated_changes_and_shows_only_the_part_that_differs(self):
        page = "def page(name):\n    return 'x' * 300 + 'version 1' + name + 'y' * 300\n"
        test = ("import pytest\nfrom site_page import page\n\n\n"
                "@pytest.mark.parametrize('name', ['a', 'b', 'c', 'd', 'e'])\n"
                "def test_page(name):\n    assert name in page(name)\n")
        self.commit({"site_page.py": page, "test_page.py": test})
        self.commit({"site_page.py": page.replace("version 1", "version 2")})

        output = self.undertow()

        self.assertEqual(output.count("site_page.page("), 1)
        self.assertIn("and 4 more calls with the same change", output)
        self.assertRegex(output, r"before  …x+version 1ay+…\n     after   …x+version 2ay+…\n")
        self.assertLess(max(map(len, output.splitlines())), 140)
        self.assertEqual(len(self.report()["differences"]), 5)

    def test_says_when_a_changed_input_prevents_a_comparison(self):
        shop = ("from dataclasses import dataclass\n\n\n@dataclass\nclass Order:\n    total: int\n\n\n"
                "def fee(order):\n    return 0 if order.total >= 100 else 5\n\n\ndef code():\n    return 'x'\n\n\n"
                "def check(number):\n    return True\n")
        test = ("import random\nfrom shop import check, code, fee, Order\n\n\ndef test_fee():\n"
                "    assert fee(Order(20)) == 5\n    assert fee(Order(100)) in (0, 5) and code()\n\n\n"
                "def test_check():\n    assert check(random.SystemRandom().random())\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("total: int", "total: int\n    note: str = ''").replace(">=", ">")})

        output = self.undertow()

        self.assertIn("Not fully compared, so a change can hide here\n\n"
                      "  shop.fee  2 calls got a different input\n"
                      "     before  (Order(total=100)) gives 0\n"
                      "     after   (Order(total=100, note='')) gives 5\n", output)
        self.assertIn("No difference in the 1 call that Undertow could compare. 2 more were not fully compared.", output)
        self.assertNotIn("shop.check", output)
        self.assertIn("1 call varied between runs and was left out.", output)
        report = self.report()
        self.assertEqual(report["calls"], {"same": 1, "changed": 0, "varied": 1, "not_compared": 2})
        self.assertEqual(report["not_compared"], [{
            "function": "shop.py::fee", "reason": "input_changed", "calls": 2, "test": "test_shop.py::test_fee",
            "before": {"arguments": "Order(total=100)", "result": "0"},
            "after": {"arguments": "Order(total=100, note='')", "result": "5"}}])

    def test_compares_a_function_that_moved_to_another_file(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        self.commit({"shop.py": shop, "test_shop.py": "import shop\n\n\ndef test_fee():\n    assert shop.fee(100) in (0, 5)\n"})
        self.commit({"shop.py": "from billing import fee\n", "billing.py": shop.replace(">=", ">")})

        output = self.undertow()

        self.assertIn("your tests still pass", output)
        self.assertIn("shop.fee(100), now in billing.py\n     before  0\n     after   5\n", output)
        self.assertIn("def test_fee_kept():\n      assert fee(100) == 5\n", self.undertow("new", command="keep"))

    def test_tries_inputs_close_to_the_tested_ones_in_a_function_that_moved(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        self.commit({"shop.py": shop, "test_shop.py": "import shop\n\n\ndef test_fee():\n    assert shop.fee(20) == 5\n"})
        self.commit({"shop.py": "from billing import fee\n", "billing.py": shop.replace(">=", ">")})

        output = self.undertow()

        self.assertIn("Changed for inputs your tests do not use", output)
        self.assertIn("shop.fee(100), now in billing.py\n     before  0\n     after   5\n", output)

    def test_leaves_out_inputs_that_change_order_by_themselves(self):
        # The number of the run decides the order, as a random shuffle could. The runs alternate between the commits,
        # so the first call differs twice in the same way by chance.
        runs = self.work / "runs"
        runs.touch()
        shop = ("from pathlib import Path\n\nRUNS = Path(" + repr(str(runs)) + ")\nRUNS.write_text(RUNS.read_text() + '.')\n"
                "ORDER = ['', 'abc', 'bac', 'acb', 'bca'][len(RUNS.read_text())]\n\n\n"
                "def step(name):\n    return 1\n\n\ndef fee():\n    return 5\n")
        test = "import shop\n\n\ndef test_order():\n    assert all(map(shop.step, shop.ORDER)) and shop.fee()\n"
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return 5", "return 4 + 1")})

        output = self.undertow()

        self.assertNotIn("Not fully compared", output)
        self.assertIn("2 calls varied between runs", output)

    def test_names_functions_that_a_test_no_longer_calls(self):
        shop = "def tax():\n    return 1\n\n\ndef fee():\n    return 5\n\n\ndef names():\n    return ['a', 'b']\n"
        test = ("import pytest\nimport shop\n\n\ndef test_fee():\n    for name in ('tax', 'fee'):\n"
                "        assert getattr(shop, name, int)() in (0, 5, 1)\n\n\n"
                "@pytest.mark.parametrize('name', shop.names())\ndef test_name(name):\n    assert shop.fee()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("def tax():\n    return 1\n\n\n", "").replace(", 'b'", "")})

        output = self.undertow()

        self.assertIn("  shop.tax  1 call is no longer made, for example in test_shop.py::test_fee\n"
                      "  shop.fee  1 call is no longer made, for example in test_shop.py::test_name[b]\n", output)
        self.assertIn("No difference in the 2 calls that Undertow could compare.", output)

    def test_repeats_more_tests_than_a_command_line_can_hold(self):
        shop = "def fee(number):\n    return 5\n"
        test = ("import pytest\nfrom shop import fee\n\n\n@pytest.mark.parametrize('number', range(1_100), "
                "ids=lambda number: f'{number:02000}')\ndef test_fee(number):\n    assert fee(number)\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("5", "6")})

        self.assertIn("1100 calls compared · 0 same · 1100 changed", self.undertow())

    def test_lists_the_reason_when_no_call_could_be_compared(self):
        shop = "def fee():\n    return 5\n"
        self.commit({"shop.py": shop, "test_shop.py": "import shop\n\n\ndef test_fee():\n"
                                                      "    assert getattr(shop, 'fee', int)() in (0, 5)\n"})
        self.commit({"shop.py": "def charge():\n    return 6\n"})

        output = self.undertow(code=1)

        self.assertIn("shop.fee  1 call is no longer made", output)
        self.assertIn("Undertow could fully compare none of the calls your tests make.", output)

    def test_leaves_out_results_that_vary_between_runs(self):
        shop = "import random\n\n\ndef code():\n    return random.SystemRandom().random()\n\n\ndef fee():\n    return 5\n"
        test = "from shop import code, fee\n\n\ndef test_code():\n    assert code() < fee()\n"
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return random", "return 0 + random")})

        output = self.undertow()

        self.assertNotIn("Changed", output)
        self.assertIn("1 call varied between runs and was left out.", output)

    def test_leaves_out_an_order_that_changes_by_itself(self):
        # Python orders a set of objects by address. Here the number of the run decides instead. The runs alternate
        # between the commits, so the first four repeat one difference by chance. In the fifth, the old order changes.
        runs = self.work / "runs"
        runs.touch()
        shop = ("from pathlib import Path\n\nRUNS = Path(" + repr(str(runs)) + ")\n"
                "RUNS.write_text(RUNS.read_text() + '.')\nSWAPPED = len(RUNS.read_text()) in (2, 4, 5)\n\n\n"
                "class Item:\n    def __init__(self, name, address):\n        self.name, self.address = name, address\n\n"
                "    def __hash__(self):\n        return self.address\n\n    def __repr__(self):\n        return self.name\n\n\n"
                "def items():\n    return list({Item('pen', SWAPPED), Item('ink', not SWAPPED)})\n\n\n"
                "def fee():\n    return 5\n")
        test = "from shop import fee, items\n\n\ndef test_items():\n    assert len(items()) == 2\n    assert fee()\n"
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return 5", "return 6")})

        output = self.undertow()

        self.assertNotIn("shop.items", output)
        self.assertIn("1 call varied between runs", output)
        self.assertIn("shop.fee()\n     before  5\n     after   6\n", output)

    def test_reports_a_stable_change_of_order(self):
        shop = "def names(items):\n    return sorted(items)\n\n\ndef unique(items):\n    return list(dict.fromkeys(items))\n"
        self.commit({"shop.py": shop, "test_shop.py": "from shop import names, unique\n\n\ndef test_names():\n"
                                                      "    assert names(['pen', 'ink']) and unique(['pen', 'ink'])\n"})
        self.commit({"shop.py": shop.replace("sorted(items)", "sorted(items, reverse=True)")
                                    .replace("list(dict.fromkeys(items))", "sorted(dict.fromkeys(items))")})

        output = self.undertow()

        self.assertIn("     before  ['ink', 'pen']\n     after   ['pen', 'ink']\n", output)
        self.assertIn("     before  ['pen', 'ink']\n     after   ['ink', 'pen']\n", output)
        self.assertNotIn("varied between runs", output)

    def test_repeats_with_new_objects_in_other_places(self):
        # Otherwise an order that depends on addresses can stay the same on each commit by accident.
        places = self.work / "places"
        shop = "def place(size):\n    return id(bytes(size) if size else object())\n\n\ndef fee():\n    return 5\n"
        test = ("from parts import PLACES\nfrom shop import fee, place\n\n\ndef test_places():\n"
                "    seen = [{place(size) for _ in range(150)} for size in (0, 300)] + [set(PLACES)]\n"
                f"    with open({str(places)!r}, 'a') as stream:\n        print(*map(len, seen), file=stream)\n    assert fee()\n")
        modules = {f"parts/part_{number}.py": "from . import PLACES\n\nPLACES.append(id(object()))\n" for number in range(60)}
        package = "PLACES = []\n" + "".join(f"from . import part_{number}\n" for number in range(60))
        self.commit({"shop.py": shop, "test_shop.py": test, "parts/__init__.py": package, **modules})
        self.commit({"shop.py": shop.replace("return 5", "return 6")})

        self.undertow()

        repeated = [int(count) for line in places.read_text().splitlines()[2:] for count in line.split()]
        self.assertEqual(len(repeated), 6)
        self.assertGreater(min(repeated), 10, repeated)

    def test_matches_calls_within_their_own_thread(self):
        # Two threads call the same method. The change also decides which of them is faster.
        shop = ("SERVER_FIRST = False\n\n\nclass Connection:\n    def __init__(self, *messages):\n"
                "        self._messages = list(messages)\n\n    def read(self):\n        return self._messages.pop(0)\n")
        test = ("import threading\nfrom shop import Connection, SERVER_FIRST\n\n\ndef test_both_ends():\n"
                "    client, server = Connection('pong', 'bye'), Connection('ping', 'close')\n"
                "    steps = [lambda: [client.read(), client.read()], lambda: [server.read(), server.read()]]\n"
                "    turns = [threading.Event(), threading.Event()]\n\n"
                "    def run(number):\n        assert turns[number].wait(10)\n        steps[number]()\n"
                "        turns[1 - number].set()\n\n"
                "    thread = threading.Thread(target=run, args=(1,))\n    thread.start()\n"
                "    turns[SERVER_FIRST].set()\n    run(0)\n    thread.join()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("False", "True").replace("self._messages.pop(0)",
                                                                       "self._messages.pop(0).replace('close', 'stop')")})

        self.undertow()

        self.assertEqual([(item["before"], item["after"]) for item in self.report()["differences"]],
                         [("'close'", "'stop'")])

    def test_leaves_out_what_threads_share_by_chance(self):
        # Chance decides which thread takes which item. Here the number of the run decides, as in the test for order.
        runs = self.work / "runs"
        runs.touch()
        shop = ("from pathlib import Path\n\nRUNS = Path(" + repr(str(runs)) + ")\n"
                "RUNS.write_text(RUNS.read_text() + '.')\nITEMS = ['pen', 'ink']\n"
                "if len(RUNS.read_text()) in (2, 4, 5):\n    ITEMS.reverse()\n\n\n"
                "def take():\n    return ITEMS.pop()\n\n\ndef fee():\n    return 5\n")
        test = ("from concurrent.futures import ThreadPoolExecutor\nfrom shop import fee, take\n\n\n"
                "def test_items():\n    with ThreadPoolExecutor() as pool:\n"
                "        assert pool.submit(take).result() and pool.submit(fee).result()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return 5", "return 6")})

        output = self.undertow()

        self.assertNotIn("shop.take", output)
        self.assertIn("1 call varied between runs", output)
        self.assertIn("shop.fee()\n     before  5\n     after   6\n", output)

    def test_lists_a_changed_input_only_in_the_thread_that_makes_the_call(self):
        # The number of the run decides which thread is faster. The change gives the message of the server a new field.
        runs = self.work / "runs"
        runs.touch()
        shop = ("from dataclasses import dataclass\nfrom pathlib import Path\n\nRUNS = Path(" + repr(str(runs)) + ")\n"
                "RUNS.write_text(RUNS.read_text() + '.')\nSERVER_FIRST = len(RUNS.read_text()) in (2, 3)\n\n\n"
                "@dataclass\nclass Message:\n    text: str\n\n\ndef send(message):\n    return len(str(message))\n")
        test = ("import threading\nfrom shop import Message, send, SERVER_FIRST\n\n\ndef test_both_ends():\n"
                "    server = threading.Thread(target=lambda: send(Message('pong')))\n"
                "    if SERVER_FIRST:\n        server.start()\n        server.join()\n"
                "    assert send('ping')\n    if not SERVER_FIRST:\n        server.start()\n        server.join()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("text: str", "text: str\n    size: int = 4")})

        self.undertow()

        self.assertEqual([(item["function"], item["reason"], item["calls"], item["before"]["arguments"],
                           item["after"]["arguments"]) for item in self.report()["not_compared"]],
                         [("shop.py::send", "input_changed", 1, "Message(text='pong')", "Message(text='pong', size=4)")])

    def test_compares_equal_inputs_when_pool_threads_swap_them(self):
        # Each run starts with another amount. The change also replaces one of them, which must not move the others.
        runs = self.work / "runs"
        runs.touch()
        shop = ("from pathlib import Path\n\nRUNS = Path(" + repr(str(runs)) + ")\nRUNS.write_text(RUNS.read_text() + '.')\n"
                "FIRST = len(RUNS.read_text()) % 3\nORDER = ([20, 100, 101] * 2)[FIRST:FIRST + 3]\n\n\n"
                "def fee(amount):\n    return 0 if amount >= 100 else 5\n")
        test = ("from concurrent.futures import ThreadPoolExecutor\nimport shop\n\n\ndef test_fee():\n"
                "    with ThreadPoolExecutor(1) as pool:\n        assert len(list(pool.map(shop.fee, shop.ORDER))) == 3\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace(">=", ">").replace("[20", "[1")})

        self.undertow()

        report = self.report()
        self.assertEqual([(item["arguments"], item["before"], item["after"]) for item in report["differences"]],
                         [("100", "0", "5")])
        self.assertEqual(report["calls"], {"same": 1, "changed": 1, "varied": 0, "not_compared": 1})
        self.assertEqual([(item["before"]["arguments"], item["after"]["arguments"]) for item in report["not_compared"]],
                         [("20", "1")])

    def test_a_busy_thread_does_not_use_up_the_limit_of_another(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        test = ("import threading\nfrom shop import fee\n\n\ndef test_fee():\n"
                "    thread = threading.Thread(target=lambda: [fee(20) for _ in range(403)])\n"
                "    thread.start()\n    thread.join()\n    assert fee(100) in (0, 5)\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace(">=", ">")})

        self.undertow()

        report = self.report()
        self.assertEqual([(item["arguments"], item["before"], item["after"]) for item in report["differences"]],
                         [("100", "0", "5")])
        self.assertEqual([(item["reason"], item["calls"]) for item in report["not_compared"]], [("too_many_calls", 3)])

    def test_matches_calls_when_the_function_of_a_thread_is_renamed(self):
        shop = ("import threading\n\n\ndef fee(amount):\n    return 0 if amount >= 100 else 5\n\n\n"
                "def start(action):\n    def run():\n        action()\n\n"
                "    thread = threading.Thread(target=run)\n    thread.start()\n    thread.join()\n")
        test = "from shop import fee, start\n\n\ndef test_fee():\n    start(lambda: fee(100))\n"
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace(">=", ">").replace("run", "work")})

        self.undertow()

        report = self.report()
        self.assertEqual([(item["function"], item["before"], item["after"]) for item in report["differences"]],
                         [("shop.py::fee", "0", "5")])
        self.assertEqual(report["not_compared"], [])

    def test_compares_calls_that_contain_a_port_the_system_picked(self):
        shop = ("def page(server):\n    return f'{server}/stock'\n\n\n"
                "def default():\n    return 'http://127.0.0.1:8080'\n")
        test = ("import socket\nfrom shop import default, page\n\n\n"
                "def free_port():\n    with socket.socket() as probe:\n        probe.bind(('127.0.0.1', 0))\n"
                "        return probe.getsockname()[1]\n\n\n"
                "def test_running_server():\n    with socket.create_server(('127.0.0.1', 0)) as server:\n"
                "        assert page(f'http://127.0.0.1:{server.getsockname()[1]}')\n\n\n"
                "def test_free_port():\n    assert page(f'http://localhost:{free_port()}')\n\n\n"
                "def test_default():\n    assert default()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("stock", "items").replace("8080", "9090")})

        output = self.undertow()

        self.assertNotIn("varied between runs", output)
        self.assertEqual([(item["before"], item["after"]) for item in self.report()["differences"]], [
            ("'http://127.0.0.1:<port>/stock'", "'http://127.0.0.1:<port>/items'"),
            ("'http://localhost:<port>/stock'", "'http://localhost:<port>/items'"),
            # The project chose this port itself.
            ("'http://127.0.0.1:8080'", "'http://127.0.0.1:9090'")])

    def test_looks_only_once_at_a_call_inside_the_project(self):
        # Python reports each look to the hook that finds the picked ports, so more of them slow a whole suite down.
        shop = ("def rate(amount):\n    return amount\n\n\n"
                "def total(count):\n    return sum(rate(number) for number in range(count))\n")
        test = ("import sys\nfrom shop import total\n\nlooks = []\n\n\ndef hook(event, arguments):\n"
                "    if event in ('sys._getframe', 'builtins.id'):\n        looks.append(event)\n\n\n"
                "def test_total():\n    sys.addaudithook(hook)\n    assert total(1000)\n    assert len(looks) < 1100\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return sum(", "return 1 + sum(")})

        self.undertow()

        self.assertEqual(self.report()["failing"], [])

    def test_observes_generators_and_coroutines(self):
        jobs = ("def chunks():\n    yield 'a'\n    yield ''\n\n\nasync def load(size):\n    return size\n\n\n"
                "def check(size):\n    if size > 3:\n        raise ValueError(size)\n")
        test = ("import asyncio\nimport pytest\nfrom jobs import chunks, check, load\n\n\n"
                "def test_jobs():\n    assert 'a' in ''.join(chunks())\n    assert asyncio.run(load(4))\n"
                "    with pytest.raises(Exception):\n        check(4)\n")
        self.commit({"jobs.py": jobs, "test_jobs.py": test})
        self.commit({"jobs.py": jobs.replace("    yield ''\n", "").replace("return size", "return str(size)")
                     .replace("ValueError", "KeyError")})

        output = self.undertow()

        self.assertIn("jobs.chunks()\n     before  yields 'a', ''\n     after   yields 'a'\n", output)
        self.assertIn("jobs.load(4)\n     before  4\n     after   '4'\n", output)
        self.assertIn("jobs.check(4)\n     before  raises ValueError\n     after   raises KeyError\n", output)

    def test_a_returned_generator_shows_the_values_that_the_caller_reads(self):
        tags = "made = []\n\n\ndef tags(count):\n    for number in range(count):\n        made.append(number)\n        yield number\n"
        test = ("from tags import made, tags\n\n\ndef test_tags():\n    unread = tags(9)\n    assert unread and not made\n"
                "    assert 1 in tags(3)\n    assert made == [0, 1]\n    assert not list(tags(0))\n    assert sum(tags(5))\n")
        self.commit({"tags.py": tags, "test_tags.py": test})
        # The function now hands out the generator of another one, which stops earlier.
        self.commit({"tags.py": tags.replace("def tags(count):", "def tags(count):\n    return _tags(min(count, 4))\n\n\n"
                                                                 "def _tags(count):")})

        output = self.undertow()

        self.assertIn("tags.tags(5)\n     before  yields 0, 1, 2, 3, 4\n     after   yields 0, 1, 2, 3\n", output)
        self.assertIn("3 calls compared · 2 same · 1 changed", output)
        self.assertNotIn("no longer pass", output)

    def test_a_generator_dropped_halfway_does_not_hide_the_next_call(self):
        tags = "def tags(count):\n    yield from range(count)\n\n\ndef again(count):\n    return tags(count)\n"
        # Python 3.12.3 says nothing when a program drops a generator that it has not finished. Newer versions do.
        test = ("import sys\nfrom tags import again, tags\n\nmonitoring = sys.monitoring\n\n\n"
                "def read_one(reader):\n    assert next(reader) == 0\n"
                "    events = monitoring.events.PY_THROW, monitoring.events.PY_UNWIND\n"
                "    watching = [monitoring.register_callback(4, event, None) for event in events]\n    reader.close()\n"
                "    for event, callback in zip(events, watching):\n        monitoring.register_callback(4, event, callback)\n\n\n"
                "def test_tags():\n    for count in range(3, 9):\n        read_one(tags(count))\n"
                "    assert list(again(2))\n    assert sum(tags(4))\n")
        self.commit({"tags.py": tags, "test_tags.py": test})
        self.commit({"tags.py": tags.replace("range(count)", "range(count - count // 4)")})

        output = self.undertow()

        self.assertIn("8 calls compared", output)
        self.assertIn("tags.tags(4)\n     before  yields 0, 1, 2, 3\n     after   yields 0, 1, 2\n", output)

    def test_shows_values_from_every_kind_of_returned_generator(self):
        shop = "".join(f"def {name}(path):\n    return [path]\n\n\n" for name in ("names", "folders", "broken", "used", "loaded"))
        changed = ("import os\n\n\ndef names(path):\n    return (name for name in 'ab')\n\n\n"
                   "def folders(path):\n    return os.walk(path)\n\n\n"
                   "def broken(path):\n    return (1 / 0 for name in 'ab')\n\n\n"
                   "def used(path):\n    result = names(path)\n    list(result)\n    return result\n\n\n"
                   "async def loaded(path):\n    return names(path)\n")
        self.commit({"shop.py": shop.replace("def loaded", "async def loaded"), "test_shop.py":
                     "import asyncio\nimport shop\n\n\ndef test_names():\n    assert list(shop.names('no'))\n\n\n"
                     "def test_folders():\n    assert not list(shop.folders('no'))\n\n\n"
                     "def test_broken():\n    assert list(shop.broken('no'))\n\n\n"
                     "def test_used():\n    assert not list(shop.used('no'))\n\n\n"
                     "def test_loaded():\n    assert next(iter(asyncio.run(shop.loaded('no'))))\n"})
        self.commit({"shop.py": changed})

        self.undertow()

        self.assertEqual({item["function"]: item["after"] for item in self.report()["differences"]},
                         {"shop.py::names": "yields 'a', 'b'", "shop.py::folders": "yields nothing",
                          "shop.py::broken": "raises ZeroDivisionError", "shop.py::used": "yields nothing",
                          "shop.py::loaded": "yields 'a'"})

    def test_compares_a_branch_with_the_main_branch(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST})
        self.git("switch", "--quiet", "--create", "refactor")
        self.commit({"feed.py": BOOLEAN_FEED})
        self.commit({"notes.txt": "A later commit without code\n"})

        self.assertIn("feed.inventory_response(2, 3)", self.undertow())
        self.assertEqual(self.git("status", "--short"), "")

    def test_compares_uncommitted_work_with_the_last_commit_on_main(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST})
        base = self.commit({"notes.txt": "An unpushed commit\n"})
        # An older remote branch must not widen the comparison.
        self.git("update-ref", "refs/remotes/origin/main", "HEAD^")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        # The edited code needs a file that Git does not know yet.
        self.write({"feed.py": "from stock import count\n" + BOOLEAN_FEED.replace("on_hand > reserved and on_hand - reserved",
                                                                                  "count(on_hand, reserved)"),
                    "stock.py": "def count(on_hand, reserved):\n    return on_hand > reserved and on_hand - reserved\n"})

        output = self.undertow()

        self.assertIn("Uncommitted work is included", output)
        self.assertNotIn("Only committed sources", output)
        self.assertIn("feed.inventory_response(2, 3)", output)
        report = self.report()
        self.assertEqual(report["base"]["sha"], base)
        self.assertIs(report["head"]["uncommitted"], True)
        # The recorded ID names exactly the bytes that were compared.
        self.assertIn(report["head"]["sha"], output)
        self.assertEqual(self.git("show", f"{report['head']['sha']}:stock.py"), (self.repo / "stock.py").read_text().strip())
        self.assertEqual(self.git("rev-parse", f"{report['head']['sha']}^"), base)

    def test_compares_uncommitted_work_with_the_point_where_the_branch_left_main(self):
        shop = "def fee():\n    return 1\n\n\ndef tax():\n    return 1\n"
        base = self.commit({"shop.py": shop, "test_shop.py": "from shop import fee, tax\n\n\n"
                                                             "def test_shop():\n    assert fee() and tax()\n"})
        self.git("switch", "--quiet", "--create", "refactor")
        self.commit({"shop.py": (shop := shop.replace("1", "2", 1))})
        self.write({"shop.py": shop.replace("1", "3")})

        output = self.undertow()

        self.assertIn("shop.fee()\n     before  1\n     after   2\n", output)
        self.assertIn("shop.tax()\n     before  1\n     after   3\n", output)
        self.assertEqual(self.report()["base"]["sha"], base)

    def test_leaves_files_index_stash_and_refs_unchanged(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST, "old.py": "", "kept.py": ""})
        self.write({"feed.py": FEED + "\n# stashed\n"})
        self.git("stash", "--quiet")
        self.write({"feed.py": FEED + "\n# staged\n", "staged.py": "", "old.py": None})
        self.git("add", "--all")
        self.write({"feed.py": BOOLEAN_FEED, "untracked.py": ""})
        # Plain git status would refresh the index after this.
        os.utime(self.repo / "kept.py", (1, 1))
        before = self.state()
        self.assertIn(".git/refs/stash", before)

        self.assertIn("feed.inventory_response(2, 3)", self.undertow())

        self.assertEqual(self.state(), before)

    def test_leaves_ignored_and_generated_files_out_of_uncommitted_work(self):
        ignore = self.work / "ignore"
        ignore.write_text("personal.txt\n")
        config = self.work / "gitconfig"
        config.write_text(f"[core]\n\texcludesFile = {ignore}\n")
        self.env["GIT_CONFIG_GLOBAL"] = str(config)
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST, ".gitignore": "secret.txt\n.venv/\n"})
        head = self.commit({"feed.py": BOOLEAN_FEED})
        generated = {"secret.txt": "", "personal.txt": "", "__pycache__/feed.pyc": "", ".undertow/old/report.json": "{}",
                     ".venv/pyvenv.cfg": "", "env/pyvenv.cfg": "",
                     "env/lib/test_library.py": "def test_library():\n    assert False\n"}
        self.write(generated)

        # None of these is a change, so the last commit is still the one to compare.
        output = self.undertow()

        self.assertNotIn("ncommitted", output)
        self.assertIn("feed.inventory_response(2, 3)", output)
        report = self.report()
        self.assertEqual((report["head"]["sha"], report["head"]["uncommitted"]), (head, False))

        self.write({"new.py": ""})
        self.assertIn("Uncommitted work is included", self.undertow())
        latest = max((self.repo / ".undertow").glob("try-*/report.json"), key=lambda path: path.stat().st_mtime_ns)
        work = json.loads(latest.read_text())["head"]["sha"]
        self.assertEqual(self.git("diff", "--name-only", "HEAD", work), "new.py")

    def test_explicit_commits_leave_uncommitted_work_out(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST})
        head = self.commit({"notes.txt": ""})
        self.write({"feed.py": BOOLEAN_FEED})

        output = self.undertow("--against", "HEAD^")

        self.assertIn("Only committed sources are compared", output)
        self.assertNotIn("inventory_response", output)
        report = self.report()
        self.assertEqual((report["head"]["sha"], report["head"]["uncommitted"]), (head, False))

    def test_explains_a_project_without_tests(self):
        self.commit({"feed.py": FEED})
        self.commit({"feed.py": BOOLEAN_FEED})

        output = self.undertow(code=1)

        self.assertIn("No test ran on both commits", output)
        self.assertIn("feed.inventory_response", output)

    def test_uses_the_projects_own_environment(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST, ".gitignore": ".venv/\n"})
        self.commit({"feed.py": BOOLEAN_FEED})
        python = self.repo / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text(f"#!/bin/sh\necho used >> '{self.work}/marker'\nexec '{sys.executable}' \"$@\"\n")
        python.chmod(0o755)

        self.assertIn("feed.inventory_response(2, 3)", self.undertow())
        self.assertTrue((self.work / "marker").is_file())

        python.write_text("#!/bin/sh\necho 'No module named pytest' >&2\nexit 1\n")
        self.assertIn("No module named pytest", self.undertow(code=1))

    def test_explains_how_to_get_pytest(self):
        self.commit({"feed.py": FEED, "test_feed.py": FEED_TEST})
        self.commit({"feed.py": BOOLEAN_FEED})
        # Undertow keeps its own dependencies here, but the project's tests cannot use pytest from them.
        venv.create(self.work / "tool")
        import yaml
        self.env["PYTHONPATH"] += os.pathsep + str(Path(yaml.__file__).parents[1])

        output = self.undertow(code=1, python=self.work / "tool" / "bin" / "python")

        problem = output.splitlines()[-1]
        self.assertIn("no .venv", problem)
        self.assertIn("python3 -m venv .venv && .venv/bin/python -m pip install pytest", problem)
        self.assertNotIn("ModuleNotFoundError", output)
        self.assertNotIn("could not run", output)

        venv.create(self.repo / ".venv")
        problem = self.undertow(code=1).splitlines()[-1]
        self.assertIn(f"Install pytest and your project's dependencies in {self.repo / '.venv'}", problem)

    def test_counts_one_call(self):
        self.commit({"shop.py": "def fee():\n    return 5\n",
                     "test_shop.py": "from shop import fee\n\n\ndef test_fee():\n    assert fee()\n"})
        self.commit({"shop.py": "def fee():\n    return 6\n"})

        self.assertIn("1 call compared · 0 same · 1 changed", self.undertow())

    def test_names_a_decorated_function_rather_than_its_wrapper(self):
        shop = ("import functools\n\n\ndef logged(function):\n    @functools.wraps(function)\n"
                "    def wrapper(*args, **options):\n        return function(*args, **options)\n    return wrapper\n\n\n"
                "@logged\ndef fee(amount, *, currency='EUR'):\n    return amount * 2\n")
        self.commit({"shop.py": shop, "test_shop.py": "from shop import fee\n\n\ndef test_fee():\n"
                                                      "    assert fee(3, currency='USD')\n"})
        self.commit({"shop.py": shop.replace("* 2", "* 3")})

        self.assertIn("shop.fee(3, currency='USD')\n     before  6\n     after   9\n", self.undertow())

    def test_describes_objects_by_their_public_state(self):
        shop = ("import tempfile\n\n\nclass Item:\n    __slots__ = ('price', '_seen')\n\n"
                "    def __init__(self, price):\n        self.price, self._seen = price, object()\n\n"
                "    def __getattr__(self, name):\n        return None\n\n\n"
                "def items():\n    return [Item(1)]\n\n\ndef folder():\n    return tempfile.mkdtemp()\n")
        self.commit({"shop.py": shop, "test_shop.py": "from shop import folder, items\n\n\ndef test_items():\n"
                                                      "    assert items() and folder()\n"})
        self.commit({"shop.py": shop.replace("Item(1)", "Item(True)")})

        output = self.undertow()

        self.assertIn("shop.items()\n     before  [Item(price=1)]\n     after   [Item(price=True)]\n", output)
        self.assertNotIn("varied", output)

    def test_a_large_value_does_not_break_a_test_that_limits_memory(self):
        shop = "def repeat(item):\n    return item * 2**22\n\n\ndef fee():\n    return 5\n"
        test = ("import tracemalloc\nimport pytest\nfrom shop import fee, repeat\n\n\n"
                "@pytest.mark.parametrize('item', [b'\\0', '\\0', bytearray(1)], ids=['bytes', 'str', 'bytearray'])\n"
                "def test_memory(item):\n    tracemalloc.start()\n    result = repeat(item)\n"
                "    peak = tracemalloc.get_traced_memory()[1]\n    tracemalloc.stop()\n"
                "    assert peak < 1.5 * len(result)\n    assert fee()\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("return 5", "return 6")})

        output = self.undertow()

        self.assertNotIn("Tests that fail on both versions", output)
        self.assertIn("shop.fee()\n     before  5\n     after   6\n", output)
        self.assertIn("3 calls compared · 0 same · 3 changed · 3 not fully compared", output)

    def test_compares_a_large_value_as_far_as_the_report_can_show_it(self):
        # The report shortens each folder to one character, so it shows more than the first part of the raw text.
        shop = ("import os\n\n\nclass Page(str):\n    def __repr__(self):\n        return f'Page of {len(self)}'\n\n\n"
                "def folders():\n    return os.getcwd() * 9_000 + 'version 1'\n\n\n"
                "def quoted():\n    return 'x' * 90_000\n\n\ndef typed():\n    return b'x' * 90_000\n\n\n"
                "def page():\n    return Page('x' * 90_000)\n\n\ndef later():\n    return 'x' * 90_000 + '1'\n")
        self.commit({"shop.py": shop, "test_shop.py": "import shop\n\n\ndef test_shop():\n    assert shop.folders() "
                                                      "and shop.quoted() and shop.typed() and shop.page() and shop.later()\n"})
        self.commit({"shop.py": shop.replace("version 1", "version 2").replace("return 'x' * 90_000\n", "return 'x' * 90_000 + \"'\"\n")
                     .replace("return b'x'", "return 'x'").replace("Page('x' * 90_000)", "Page('x' * 90_001)")
                     .replace("+ '1'", "+ '2'")})

        self.undertow()

        report = self.report()
        self.assertEqual({item["function"] for item in report["differences"]},
                         {f"shop.py::{name}" for name in ("folders", "quoted", "typed", "page")})
        self.assertLess(max(len(item[side]) for item in report["differences"] for side in ("before", "after")), 20_100)

    def test_compares_a_long_list_to_its_end(self):
        shop = ("def rows():\n    return [{'id': number, 'paid': True} for number in range(500)]\n\n\n"
                "def tree():\n    return {'a': [{'b': [{'c': [{'d': [{'e': 1}]}]}]}]}\n\n\n"
                "def lines():\n    for number in range(500):\n        yield number\n")
        self.commit({"shop.py": shop, "test_shop.py": "import shop\n\n\ndef test_shop():\n"
                                                      "    assert len(shop.rows()) == len(list(shop.lines())) == 500 and shop.tree()\n"})
        self.commit({"shop.py": shop.replace("'paid': True", "'paid': number < 499").replace("yield number", "yield number % 499")
                     .replace("{'e': 1}", "{'e': 2}")})

        output = self.undertow()

        self.assertRegex(output, r"shop.rows\(\)\n     before  ….*'paid': True}\]\n     after   ….*'paid': False}\]\n")
        self.assertIn("{'e': 1}]}]}]}]}\n     after   {'a': [{'b': [{'c': [{'d': [{'e': 2}]}]}]}]}\n", output)
        self.assertRegex(output, r"shop.lines\(\)\n     before  ….*498, 499\n     after   ….*498, 0\n")

    def test_says_when_it_did_not_compare_everything(self):
        shop = ("def rows():\n    return list(range(100_000))\n\n\ndef text():\n    return 'x' * 100_000\n\n\n"
                "def lines():\n    for number in range(100_000):\n        yield number\n\n\n"
                "def nested():\n    value = 1\n    for _ in range(50):\n        value = [value]\n    return value\n\n\ndef step(number):\n    return number\n")
        test = ("import shop\n\n\ndef test_shop():\n    assert shop.rows() and shop.text() and list(shop.lines()) "
                "and shop.nested()\n\n\ndef test_steps():\n    for number in range(1_000):\n        shop.step(number)\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace("list(range(100_000))", "[*range(99_999), 0]")
                     .replace("'x' * 100_000", "'x' * 100_001").replace("yield number", "yield min(number, 99_998)")
                     .replace("value = 1", "value = 2").replace("return number", "return min(number, 998)")})

        output = self.undertow()

        for name in ("rows", "text", "lines", "nested"):
            self.assertIn(f"  shop.{name}  1 call gave a result too large to read to its end.", output)
        self.assertIn("  shop.step  600 calls came after the first 400 in the same test\n", output)
        self.assertIn("No difference in the 400 calls that Undertow could compare. 604 more were not", output)

    def test_tries_inputs_close_to_the_calls_that_tests_make(self):
        shop = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
        self.commit({"shop.py": shop, "test_shop.py": "from shop import fee\n\n\ndef test_fee():\n"
                                                      "    assert fee(20) == 5\n    assert fee(250) == 0\n"})
        self.commit({"shop.py": shop.replace(">=", ">")})

        output = self.undertow()

        self.assertIn("Changed for inputs your tests do not use\n\n  1  shop.fee(100)\n"
                      "     before  0\n     after   5\n", output)
        self.assertNotIn("your tests still pass", output)
        report = self.report()
        self.assertEqual(report["status"], "observed_difference")
        self.assertEqual([(item["group"], item["arguments"]) for item in report["differences"]], [("nearby", "100")])

    def test_finds_the_missing_cent_in_the_credit_split_example(self):
        example = ROOT / "evaluation" / "replay-examples" / "credit-split"
        # pytest does not collect the example's own file name.
        self.commit({"credit_split.py": (example / "source" / "credit_split.py").read_text(),
                     "test_credit_split.py": (example / "source" / "existing_tests.py").read_text()})
        self.git("apply", example / "candidate.patch")

        output = self.undertow()

        self.assertIn("Changed for inputs your tests do not use\n\n  1  credit_split.allocate_credit(901, [2500, 5000])\n"
                      "     before  [300, 600]\n     after   [300, 601]\n"
                      "     close to a call in test_credit_split.py::test_credit_is_proportional_to_group_subtotals\n", output)

    def test_never_calls_a_function_with_side_effects_with_new_inputs(self):
        log = self.work / "sent"
        send = f"def send(amount):\n    with open({str(log)!r}, 'a') as stream:\n        stream.write(f'{{amount}}\\n')\n"
        # Every function charges the amount, each in a way that is harder to see.
        shop = ("import bank\nfrom bank import send\n\n\n" + send.replace("send", "send_here")
                + "\n\nclass Client:\n    def index(self, amount):\n        send(amount)\n\n"
                  "    def pay(self, amount):\n        send(amount)\n        return amount >= 100\n\n\n"
                  "def charging(function):\n    def wrapper(amount):\n        send(amount)\n        return function(amount)\n"
                  "    return wrapper\n\n\nclient = Client()\n"
                + send.replace("send", "direct") + "    return amount >= 100\n")
        routes = {"imported": "send(amount)", "through_module": "bank.send(amount)", "helper": "send_here(amount)",
                  "known_method_name": "client.index(amount)", "as_value": "list(map(send, [amount]))",
                  "in_lambda": "sorted([amount], key=lambda item: send(item) or 0)",
                  "renamed": "charge = send\n    charge(amount)"}
        for name, code in routes.items():
            shop += f"\n\ndef {name}(amount):\n    {code}\n    return amount >= 100\n"
        shop += ("\n\ndef by_default(amount, charge=send):\n    charge(amount)\n    return amount >= 100\n"
                 "\n\n@charging\ndef decorated(amount):\n    return amount >= 100\n")
        plain = ["direct", *routes, "by_default", "decorated"]
        test = ("import shop\n\n\ndef test_shop():\n" + "".join(f"    shop.{name}(20)\n" for name in plain)
                + "    shop.client.pay(20)\n")
        self.commit({"bank.py": send, "shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace(">=", ">")})

        output = self.undertow()

        # The tests charge 20 once per function and commit. Nothing else is ever charged.
        self.assertEqual(log.read_text().split(), ["20"] * 2 * (len(plain) + 1))
        self.assertNotIn("inputs your tests do not use\n", output)
        self.assertIn("11 changed functions got no new inputs", output)
        nearby = self.report()["nearby"]
        self.assertEqual(nearby["tried"], {})
        self.assertEqual(set(nearby["skipped"]), {f"shop.py::{name}" for name in (*plain, "Client.pay")})

    def test_tries_new_inputs_only_when_the_function_alone_repeats_its_recorded_result(self):
        shop = "LIMIT = 100\n\n\ndef free(amount):\n    return amount >= LIMIT\n"
        test = ("import shop\n\n\ndef test_free(monkeypatch):\n    monkeypatch.setattr(shop, 'LIMIT', 10)\n"
                "    assert shop.free(20)\n")
        self.commit({"shop.py": shop, "test_shop.py": test})
        self.commit({"shop.py": shop.replace(">=", ">")})

        self.assertNotIn("inputs your tests do not use\n", self.undertow())

        self.assertRegex(self.report()["nearby"]["skipped"]["shop.py::free"], "different result")

    def test_gives_up_on_a_new_input_that_never_finishes(self):
        shop = ("def steps(amount):\n    count = 0\n    while amount != 0:\n        amount -= 2\n        count += 1\n"
                "    return count\n")
        self.commit({"shop.py": shop, "test_shop.py": "from shop import steps\n\n\ndef test_steps():\n"
                                                      "    assert steps(4) == 2\n"})
        self.commit({"shop.py": shop.replace("return count", "return count + 0")})

        self.assertIn("No difference in the 1 call your tests make.", self.undertow())

        self.assertRegex(self.report()["nearby"]["skipped"]["shop.py::steps"], "did not finish")


if __name__ == "__main__":
    unittest.main()
