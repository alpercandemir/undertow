"""A disposable order store served on Undertow's loopback listener."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import socket
import uuid

ORDER = Path(os.environ["UNDERTOW_STATE"]) / "order.json"


class Orders(BaseHTTPRequestHandler):
    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/ready":
            self.reply(200, {})
        elif self.path == "/orders/1" and ORDER.exists():
            self.reply(200, json.loads(ORDER.read_bytes()))
        else:
            self.reply(404, {})

    def do_POST(self):
        if self.path != "/orders" or ORDER.exists():
            return self.reply(409, {})
        if json.loads(self.rfile.read(int(self.headers["Content-Length"]))) != {"sku": "tea"}:
            return self.reply(400, {})
        order = {"discount": 0}
        ORDER.write_text(json.dumps(order))
        self.reply(201, dict(order, request_id=uuid.uuid4().hex))


with HTTPServer(("127.0.0.1", 0), Orders, bind_and_activate=False) as server:
    server.socket.close()
    server.socket = socket.socket(fileno=int(os.environ["UNDERTOW_FD"]))
    server.serve_forever()
