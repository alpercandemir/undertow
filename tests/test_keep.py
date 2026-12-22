"""Keep one side of a finding as a test, as a person would after undertow try."""

import subprocess
import sys
import unittest

from trial_project import TrialProject

SHOP = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
SHOP_TEST = ("from shop import fee\n\n\ndef test_fee():\n"
             "    assert fee(20) == 5\n    assert fee(250) == 0\n")


class Keep(TrialProject):
    def keep(self, *args, code=0):
        return self.undertow(*args, code=code, command="keep")

    def kept(self):
        """Read every kept test."""
        return {path.relative_to(self.repo).as_posix(): path.read_text() for path in self.repo.rglob("*kept*.py")
                if not path.is_relative_to(self.repo / ".undertow")}

    def change(self, before, after, test, name="shop.py", at="tests/test_shop.py"):
        """Commit a tested module, edit it without a commit and compare."""
        self.commit({name: before, at: test})
        self.write({name: after})
        return self.undertow()

    def test_keeps_the_old_behavior_as_an_ordinary_test(self):
        output = self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST)
        self.assertIn("  1  shop.fee(100)\n     before  0\n     after   5\n", output)
        self.assertIn("Keep one as a test: undertow keep old 1 or undertow keep new 1", output)

        output = self.keep("old", "1")

        test = "from shop import fee\n\n\ndef test_fee_kept():\n    assert fee(100) == 0\n"
        self.assertEqual(self.kept(), {"tests/test_fee_kept.py": test})
        self.assertIn("Saved tests/test_fee_kept.py\n", output)
        self.assertIn("      assert fee(100) == 0\n", output)
        self.assertIn("Passes on the old commit. Fails on the new one, where fee(100) gives 5.\n", output)
        self.assertIn("Your current code gives 5, so this test fails until you change it.", output)

    def pytest(self, *args):
        """Run the project's tests the ordinary way, without Undertow."""
        run = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                             cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=60)
        return run.returncode, run.stdout

    def refused(self, *args, reason):
        output = self.keep(*args, code=1)
        self.assertIn("Nothing was saved.", output)
        self.assertIn(reason, output)
        self.assertEqual(self.kept(), {})

    def test_keeps_the_new_behavior_and_changes_nothing_else(self):
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST)
        before = self.state()

        output = self.keep("new")

        self.assertIn("    assert fee(100) == 5\n", self.kept()["tests/test_fee_kept.py"])
        self.assertIn("Passes on the new commit. Fails on the old one, where fee(100) gives 0.\n", output)
        self.assertNotIn("current code", output)
        after = self.state()
        del after["tests/test_fee_kept.py"]
        self.assertEqual(after, before)
        self.assertEqual(self.pytest()[0], 0)
        # The next change inherits the check.
        self.write({"shop.py": SHOP})
        code, output = self.pytest()
        self.assertEqual((code, "test_fee_kept" in output), (1, True))

    def test_keeps_zero_and_false_apart(self):
        stock = ("def stock(n):\n    return n\n\n\ndef shelf(n):\n    return [n]\n\n\n"
                 "def price(n):\n    return n\n")
        changed = stock.replace("return n\n", "return n or False\n", 1).replace("[n]", "[n or False]")
        changed = changed.replace("def price(n):\n    return n", "def price(n):\n    return n + 0.0")
        self.change(stock, changed, "from shop import price, shelf, stock\n\n\ndef test_empty():\n"
                             "    assert stock(0) == 0\n    assert shelf(0) == [0]\n    assert price(2) == 2\n")
        numbers = {item["function"].split("::")[1]: str(item["number"]) for item in self.report()["differences"]}

        for side, name, body in (
            ("old", "stock", "    result = stock(0)\n    assert result == 0\n    assert type(result) is int\n"),
            ("old", "shelf", "    assert repr(shelf(0)) == '[0]'\n"),
            ("new", "price", "    result = price(2)\n    assert result == 2.0\n    assert type(result) is float\n"),
        ):
            self.keep(side, numbers[name])
            self.assertTrue(self.kept()[f"tests/test_{name}_kept.py"].endswith(f"():\n{body}"), self.kept())
        self.keep("new", numbers["stock"])
        self.assertIn("    assert stock(0) is False\n", self.kept()["tests/test_stock_kept_2.py"])

    def test_keeps_exceptions(self):
        shop = ("class Late(Exception):\n    pass\n\n\ndef check(size):\n    if size > 3:\n"
                "        raise ValueError(size)\n")
        self.change(shop, shop.replace("ValueError", "Late"),
                    "import pytest\nfrom shop import check\n\n\ndef test_check():\n"
                    "    with pytest.raises(Exception):\n        check(4)\n")

        output = self.keep("old")
        self.assertIn("where check(4) raises Late.", output)
        self.keep("new")

        self.assertEqual(self.kept(), {
            "tests/test_check_kept.py": "import pytest\n\nfrom shop import check\n\n\ndef test_check_kept():\n"
                                        "    with pytest.raises(ValueError):\n        check(4)\n",
            "tests/test_check_kept_2.py": "import pytest\n\nfrom shop import Late, check\n\n\n"
                                          "def test_check_kept_2():\n"
                                          "    with pytest.raises(Late):\n        check(4)\n"})

    def test_refuses_a_test_that_would_pass_on_both_commits(self):
        shop = "def find(key):\n    raise LookupError(key)\n"
        self.change(shop, shop.replace("LookupError", "KeyError"),
                    "import pytest\nfrom shop import find\n\n\ndef test_find():\n"
                    "    with pytest.raises(LookupError):\n        find(4)\n")

        self.refused("old", reason="would also pass on the new commit")

    def test_refuses_calls_that_are_not_simple_code(self):
        shop = ("class Cart:\n    def total(self, price):\n        return price\n\n    @staticmethod\n"
                "    def tax(price):\n        return price\n\n\n"
                "def size(cart):\n    return 1\n\n\ndef chunks(n):\n    yield n\n\n\n"
                "async def load(n):\n    return n\n\n\ndef build(n):\n    return Cart\n\n\n"
                "def outer():\n    def inner(n):\n        return n\n    return inner\n")
        changed = (shop.replace("return price", "return price + 1").replace("return 1\n", "return 2\n")
                   .replace("yield n", "yield n + 1").replace("    return n\n\n\ndef build", "    return n + 1\n\n\ndef build")
                   .replace("return Cart", "return Cart()").replace("        return n\n", "        return n + 1\n"))
        output = self.change(shop, changed,
                             "import asyncio\nimport shop\n\n\ndef test_shop():\n    cart = shop.Cart()\n"
                             "    assert cart.total(10) and cart.tax(10) and shop.size(cart) and list(shop.chunks(1))\n"
                             "    assert asyncio.run(shop.load(1)) and shop.build(1) and shop.outer()(1)\n")
        self.assertNotIn("Keep one as a test", output)
        numbers = {item["function"].split("::")[1]: str(item["number"]) for item in self.report()["differences"]}

        output = self.keep("old", numbers["Cart.total"], code=1)
        self.assertIn("Cannot write shop.Cart.total(10) as a simple test, because it needs a Cart object. "
                      "Nothing was saved.\n", output)
        for name, reason in {"Cart.tax": "belongs to the class Cart", "size": "arguments are not short, plain values",
                             "chunks": "yields its results", "load": "async function", "build": "result to keep is not",
                             "outer.<locals>.inner": "defined inside another function"}.items():
            with self.subTest(name):
                self.refused("old", numbers[name], reason=reason)

    def test_refuses_a_port_that_changes_on_every_run(self):
        shop = "def page(server):\n    return f'{server}/stock'\n"
        self.change(shop, shop.replace("stock", "items"),
                    "import socket\nfrom shop import page\n\n\ndef test_page():\n"
                    "    with socket.create_server(('127.0.0.1', 0)) as server:\n"
                    "        assert page(f'http://127.0.0.1:{server.getsockname()[1]}')\n")

        self.refused("old", reason="its arguments contain a port that the system picked")

    def test_never_overwrites_a_file(self):
        self.write({"tests/test_fee_kept.py": "# mine\n", "other/test_fee_kept_2.py": "", ".gitignore": "*_3.py\n",
                    "tests/test_fee_kept_3.py": "# ignored\n"})
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST)

        self.assertIn("Saved tests/test_fee_kept_4.py", self.keep("old"))
        saved = self.state()
        self.assertEqual(saved["tests/test_fee_kept.py"], b"# mine\n")
        self.assertEqual(saved["tests/test_fee_kept_3.py"], b"# ignored\n")

        self.assertIn("tests/test_fee_kept_4.py already keeps this result. Nothing was changed.", self.keep("old"))
        self.assertEqual(self.state(), saved)

    def test_refuses_a_result_that_the_test_does_not_repeat(self):
        shop = "LIMIT = 100\n\n\ndef free(amount):\n    return amount >= LIMIT\n"
        self.change(shop, shop.replace(">=", ">"),
                    "import shop\n\n\ndef test_free(monkeypatch):\n    monkeypatch.setattr(shop, 'LIMIT', 20)\n"
                    "    shop.free(20)\n")

        self.refused("old", reason="does not repeat the recorded result on the old commit")

    def test_refuses_a_failure_outside_the_assertion(self):
        # On the new code, the project's own fixture fails after the test as well.
        fixture = ("import inspect\nimport pytest\nimport shop\n\n\n@pytest.fixture(autouse=True)\ndef clean():\n    yield\n"
                   "    assert '>=' in inspect.getsource(shop)\n")
        self.commit({"tests/conftest.py": fixture})
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST.replace("250", "100"))

        self.refused("old", reason="not for the recorded reason")

    def test_refuses_a_file_that_pytest_would_not_collect(self):
        self.commit({"pytest.ini": "[pytest]\npython_files = *_checks.py\n"})
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST, at="tests/shop_checks.py")

        self.refused("old", reason="pytest does not collect the test")

    def test_follows_the_projects_own_names_and_imports(self):
        self.commit({"src/__init__.py": "", "api/__init__.py": "from api._fees import fee\n",
                     "api/_fees.py": SHOP, "api/api_test.py": SHOP_TEST.replace("shop", "api")})
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST.replace("from shop", "from src.shop"), name="src/shop.py")
        self.keep("old")
        self.assertIn("from src.shop import fee\n", self.kept()["tests/test_fee_kept.py"])
        self.assertEqual(self.pytest("tests/test_shop.py")[0], 0)

        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "Keep")
        self.write({"api/_fees.py": SHOP.replace(">=", ">")})
        self.undertow()
        self.keep("new")
        self.assertIn("from api import fee\n", self.kept()["api/fee_kept_test.py"])

    def test_checks_the_current_code_when_it_changed_after_the_run(self):
        self.change(SHOP, SHOP.replace(">=", ">"), SHOP_TEST)
        self.write({"shop.py": SHOP.replace("0 if", "7 if")})
        self.assertIn("Your current code gives 7, so this test fails until you change it.", self.keep("old"))
        self.write({"shop.py": ""})
        self.assertIn("does not pass on your current code either", self.keep("new"))

    def test_checks_a_project_with_a_generated_version_file(self):
        shop = "from ._version import version\n\n\n" + SHOP
        self.commit({"pyproject.toml": '[tool.setuptools_scm]\nversion_file = "src/shop/_version.py"\n',
                     ".gitignore": "_version.py\n", "src/shop/__init__.py": shop, "tests/test_shop.py": SHOP_TEST})
        self.write({"src/shop/_version.py": "version = '1.dev1'\n",
                    "src/shop/__init__.py": shop.replace(">=", ">")})
        self.undertow()
        # The code changes once more, so the kept test also runs on a third version.
        self.write({"src/shop/__init__.py": shop.replace(">= 100 else 5", "> 100 else 7")})

        output = self.keep("old", "1")

        self.assertIn("Passes on the old commit. Fails on the new one, where fee(100) gives 5.\n", output)
        self.assertIn("Your current code gives 7, so this test fails until you change it.", output)

    def test_explains_which_finding_it_needs(self):
        self.commit({"shop.py": SHOP})
        self.assertIn("Run undertow try first.", self.keep("old", code=1))
        self.assertIn("invalid choice", self.keep("both", code=2))
        two = SHOP + SHOP.replace("fee", "tax")
        self.change(two, two.replace(">=", ">"), SHOP_TEST + SHOP_TEST.replace("fee", "tax"))
        for args, reason in ((("old",), "Say which finding to keep"), (("old", "3"), "no finding 3"),
                             (("old", "0"), "no finding 0")):
            output = self.keep(*args, code=2)
            self.assertIn(reason, output)
            self.assertIn("numbered them 1 to 2", output)
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "Work")
        self.git("prune", "--expire=now")
        output = self.keep("old", "1", code=1)
        self.assertIn("Run undertow try again.", output)
        self.assertEqual(self.kept(), {})


if __name__ == "__main__":
    unittest.main()
