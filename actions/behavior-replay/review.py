"""Checkout entry point for python.review."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from undertow.python.review import main


if __name__ == "__main__":
    sys.exit(main())
