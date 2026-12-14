"""Supply the shared contract's echo program and translate JSON exits to returns."""

import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from undertow.command import worker


def main():
    source, target = map(Path, sys.argv[1:])
    request = json.loads(source.read_bytes())
    if request["operation"] != "execute" or request["protocol_version"] != 1:
        return worker.main()

    scenario = request["params"]["scenario"]
    if scenario != {"id": "echo", "definition": {}}:
        sys.exit("expected echo")
    scenario["definition"] = {"version": 1, "command": ["python3", "./echo.py", "{json}"],
                              "compare": {"stdout": "json"}}
    source.write_text(json.dumps(request))
    project = source.parent / "project"
    project.mkdir()
    os.chdir(project)
    Path("echo.py").write_text("import sys\nprint(sys.argv[1])\n")
    worker.main()
    response = json.loads(target.read_bytes())
    for item in response["result"]["cases"]:
        observed = item["outcome"]["exit"]
        if observed["status"] or observed["stderr"]:
            sys.exit("echo failed")
        item["outcome"] = {"returned": observed["json"]}
    target.write_text(json.dumps(response))


if __name__ == "__main__":
    main()
