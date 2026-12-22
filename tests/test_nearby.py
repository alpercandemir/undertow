"""Check which functions Undertow may call with inputs that no test used."""

import ast
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from undertow.python.nearby import extract, parse, Unsure, vary

SAFE = {
    "arithmetic": "def f(a, *, rate=0.5):\n    'Doc'\n    return round(a * rate) if a >= 100 else -a",
    "a helper and a constant": "LIMIT: Final = 100\ndef over(a):\n    return a > LIMIT\ndef f(a):\n    return over(a)",
    "a container it built": "def f(a):\n    out: list[int] = []\n    out.append(a)\n    out[0] += 1\n    return out",
    "an exception": "def f(a):\n    if a < 0:\n        raise ValueError(f'{a}')\n    return a",
    "recursion": "def f(a):\n    return f(a - 1) if a else 0",
    "a lambda": "def f(a):\n    return sorted(a, key=lambda item: item[1])",
}
UNSAFE = {
    "file access": "def f(a):\n    open('log', 'w')",
    "output": "def f(a):\n    print(a)",
    "a global write": "TOTAL = 0\ndef f(a):\n    global TOTAL\n    TOTAL += a",
    "a write into a module container": "SEEN = []\ndef f(a):\n    SEEN.append(a)",
    "an item write into a module container": "SEEN = {}\ndef f(a):\n    SEEN[a] = 1",
    "a module container under another name": "SEEN = []\ndef f(a):\n    seen = SEEN\n    seen.append(a)",
    "an attribute write": "def f(a, order):\n    order.total = a",
    "an augmented attribute write": "def f(a, order):\n    order.total += a",
    "an attribute deletion": "def f(a, order):\n    del order.total",
    "an attribute as a loop target": "def f(a, order):\n    for order.total in a: pass",
    "a write into its argument": "def f(a):\n    a[0] = 1",
    "a method that changes its argument": "def f(a):\n    a.pop()",
    "a changed argument behind a new name": "def f(a):\n    out = []\n    out = a\n    out.append(1)",
    "a container inside its own container": "def f(a):\n    out = [a]\n    out[0].append(1)",
    "an unknown method": "def f(a, client):\n    client.send(a)",
    "an unknown attribute": "def f(a, client):\n    return client.balance",
    "a function it was given": "def f(a, send):\n    send(a)",
    "a function under a new name": "def f(a):\n    run = max\n    return run(a, 1)",
    "a computed function": "def f(a):\n    return [max][0](a, 1)",
    "an imported function": "from bank import charge\ndef f(a):\n    charge(a)",
    "an imported module": "import bank\ndef f(a):\n    bank.count(a)",
    "a local import": "def f(a):\n    import bank",
    "a star import": "from bank import *\ndef f(a):\n    return max(a, 1)",
    "a builtin that the module replaced": "from bank import charge as max\ndef f(a):\n    return max(a, 1)",
    "an unsafe helper": "def send(a):\n    print(a)\ndef f(a):\n    send(a)",
    "an unsafe helper used as a value": "def send(a):\n    print(a)\ndef f(a):\n    return sorted(a, key=send)",
    "a function that is defined twice": "def f(a):\n    return a\ndef f(a):\n    return a",
    "a function that is replaced": "from bank import charge\ndef f(a):\n    return a\nf = charge",
    "a helper that is replaced": "def g(a):\n    return a\ndef f(a):\n    return g(a)\ndef h():\n    global g",
    "a decorator": "from bank import charge\n@charge\ndef f(a):\n    return a",
    "a default from elsewhere": "import bank\ndef f(a, send=bank.charge):\n    return a",
    "a shared mutable default": "def f(a, seen=[]):\n    return seen",
    "a class": "class Order: pass\ndef f(a):\n    return Order()",
    "a context manager": "def f(a):\n    with a: pass",
    "a generator": "def f(a):\n    yield a",
    "a coroutine": "async def f(a):\n    return a",
    "a nested function": "def f(a):\n    def g(): pass\n    return a",
    "dynamic code": "def f(a):\n    return eval(a)",
    "attribute access by name": "def f(a):\n    return getattr(a, 'send')(1)",
    "internals": "def f(a):\n    return a.__class__",
}


class Nearby(unittest.TestCase):
    def test_accepts_plain_computation(self):
        for label, source in SAFE.items():
            with self.subTest(label):
                compile(extract(ast.parse(source), "f"), "extracted", "exec")

    def test_refuses_everything_it_is_unsure_about(self):
        for label, source in UNSAFE.items():
            with self.subTest(label), self.assertRaises(Unsure):
                extract(ast.parse(source), "f")

    def test_refuses_methods(self):
        with self.assertRaisesRegex(Unsure, "is a method"):
            extract(ast.parse("class Cart:\n    def f(self):\n        return 1"), "Cart.f")

    def test_reads_only_literal_arguments(self):
        self.assertEqual(parse("1, [2.5, 'a'], rate=(True, None)"), ([1, [2.5, "a"]], {"rate": (True, None)}))
        for text in ("Order(total=1)", "charge()", "charge", "…", "[1, …]", "1)(2", "*[1]", "**{'a': 1}"):
            with self.subTest(text):
                self.assertIsNone(parse(text))

    def test_changes_one_number_or_string_at_a_time(self):
        self.assertEqual(list(vary(["7, [True, 2.0], code='a'"], [100, "b"])), [
            (text, "7, [True, 2.0], code='a'") for text in (
                "8, [True, 2.0], code='a'", "6, [True, 2.0], code='a'", "100, [True, 2.0], code='a'",
                "7, [True, 3.0], code='a'", "7, [True, 1.0], code='a'", "7, [True, 100.0], code='a'",
                "7, [True, 2.0], code='b'")])


if __name__ == "__main__":
    unittest.main()
