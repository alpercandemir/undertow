"""Source identity for new evaluations using the checkout replay command."""

import hashlib

from run import ROOT

REPLAY = ROOT / "actions/behavior-replay/discover.py"


def replay_digests(probes):
    files = [REPLAY, ROOT / "protocol/v1.schema.json", *sorted((ROOT / "src/undertow").rglob("*.py")), *probes]
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
