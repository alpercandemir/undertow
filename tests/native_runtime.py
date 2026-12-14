"""Allow Python-only checkouts to run the suite without native tools."""

from pathlib import Path
import shutil
import subprocess
import unittest

NODE = shutil.which("node")
TYPESCRIPT = Path(__file__).resolve().parents[1] / "src/undertow/javascript/node_modules/typescript/lib/typescript.js"

requires_node = unittest.skipUnless(
    NODE and subprocess.check_output([NODE, "--version"], timeout=5).startswith((b"v24.", b"v26.")),
    "optional Node.js 24 or 26",
)
requires_typescript = unittest.skipUnless(TYPESCRIPT.is_file(), "optional TypeScript")
