"""Execute local HTTP sequences over protocol v1."""

from pathlib import Path
import signal
import sys
import time

START = time.monotonic()
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from undertow.command import worker
from undertow.http.runtime import execute


def main():
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    worker.main(adapter="http", execute_case=execute, start=START)


if __name__ == "__main__":
    main()
