"""Supply the shared contract's echo and stock scenarios to the real Python worker."""

import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from undertow.python.worker import main, run


def contract(args, operation, params):
    args.probe = args.request.parent / "contract.py"
    if operation == "capabilities":
        return run(args, operation, params)

    # The contract runner supplies value.json and synthetic identities. Provide
    # its project code here so the production adapter needs no fixture mode.
    Path("sample.py").write_text("""import json
from pathlib import Path

def echo(value):
    return value

def stock(value):
    return json.loads(Path("value.json").read_bytes())
""")
    args.module = ["sample"]
    if operation == "discover":
        scenario = {"id": "echo", "definition": {}}
    elif operation == "execute":
        scenario = params["scenario"]
    else:
        scenario = params["expectation"]["finding"]["scenario"]
    name = scenario["id"]
    if name not in ("echo", "stock"):
        raise ValueError("Unknown contract scenario.")
    args.probe.write_text(f"""from sample import {name}
CASES = {{"count": 0, "enabled": False}}
def probe(value):
    return {name}(value)
""")
    if operation == "discover":
        result = run(args, operation, params)
        result["suggestions"][0]["scenario"] = scenario
        return result
    scenario["definition"] = {"modules": args.module, "type": "json",
                              "probe_sha256": hashlib.sha256(args.probe.read_bytes()).hexdigest()}
    return run(args, operation, params)


if __name__ == "__main__":
    main(contract)
