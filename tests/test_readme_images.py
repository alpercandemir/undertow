"""The README charts must show the numbers that the evaluation pages report."""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReadmeImages(unittest.TestCase):
    def test_committed_images_match_the_evaluation(self):
        run = subprocess.run([sys.executable, "-B", ROOT / "scripts/readme-images.py", "--check"],
                             text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
