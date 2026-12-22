"""The README charts must show the numbers that the evaluation pages report."""

from pathlib import Path
import re
import subprocess
import sys
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


class ReadmeImages(unittest.TestCase):
    def test_committed_images_match_the_evaluation(self):
        run = subprocess.run([sys.executable, "-B", ROOT / "scripts/readme-images.py", "--check"],
                             text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_images_are_readable_on_any_page_background(self):
        # Browsers choose light or dark images by the system setting. GitHub's own theme can differ from it.
        images = re.findall(r"docs/assets/readme-[\w-]+\.svg", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertTrue(images)
        for name in images:
            with self.subTest(name):
                svg = ElementTree.parse(ROOT / name).getroot()
                first = next(shape for shape in svg if not shape.tag.endswith(("title", "style")))
                self.assertTrue(first.tag.endswith("rect"))
                self.assertEqual([first.get("width"), first.get("height")], svg.get("viewBox").split()[2:])
                self.assertRegex(first.get("fill"), "^#[0-9a-f]{6}$")


if __name__ == "__main__":
    unittest.main()
