"""Serve the shared echo inputs over the production HTTP adapter."""

import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from undertow.http import worker

ECHO = """from http.server import BaseHTTPRequestHandler, HTTPServer
import os, socket

class Echo(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        self.do_GET()
        self.wfile.write(self.rfile.read(int(self.headers["Content-Length"])))

with HTTPServer(("127.0.0.1", 0), Echo, bind_and_activate=False) as server:
    server.socket.close()
    server.socket = socket.socket(fileno=int(os.environ["UNDERTOW_FD"]))
    server.serve_forever()
"""


def main():
    source, target = map(Path, sys.argv[1:])
    request = json.loads(source.read_bytes())
    if request["operation"] != "execute" or request["protocol_version"] != 1:
        return worker.main()

    params = request["params"]
    if params["scenario"] != {"id": "echo", "definition": {}}:
        sys.exit("expected echo")
    params["scenario"]["definition"] = {"version": 1, "http": {"start": ["python3", "./echo.py"], "ready": "/"}}
    for case in params["cases"]:
        case["input"] = [{"method": "POST", "path": "/", "json": case["input"], "response": {"body": "json"}}]
    source.write_text(json.dumps(request))
    project = source.parent / "project"
    project.mkdir()
    os.chdir(project)
    Path("echo.py").write_text(ECHO)
    worker.main()
    response = json.loads(target.read_bytes())
    for case in response["result"]["cases"]:
        result, = case["outcome"]["returned"]
        if result["status"] != 200:
            sys.exit("echo failed")
        case["outcome"] = {"returned": result["json"]}
    target.write_text(json.dumps(response))


if __name__ == "__main__":
    main()
