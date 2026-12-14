"""Replay a reviewed JavaScript or TypeScript export across commits."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from undertow.javascript.cli import main

if __name__ == "__main__":
    sys.exit(main())
