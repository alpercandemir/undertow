"""Fixed-destination HTTP/1 requests and typed response selection."""

from http.client import HTTPConnection, HTTPException, HTTPResponse
import re
import signal
import time

from undertow.command.runtime import Unavailable, structured
from undertow.protocol import encode

LIMIT = 64 * 1024


class HeaderReader:
    """Require a complete, bounded header block even when the peer closes early."""

    def __init__(self, stream):
        self.stream = stream
        self.remaining = LIMIT

    def readline(self, limit=-1):
        line = self.stream.readline(self.remaining + 1)
        self.remaining -= len(line)
        if self.remaining < 0:
            raise Unavailable("header size limit exceeded (64 KiB)")
        if not line.endswith(b"\r\n"):
            raise Unavailable("malformed HTTP response (incomplete headers)")
        return line

    def close(self):
        self.stream.close()


class Response(HTTPResponse):
    def begin(self):
        # Keep the standard library's status, header and chunked body parsing.
        stream = self.fp
        try:
            self.fp = HeaderReader(stream)
            super().begin()
        finally:
            self.fp = stream


def read_body(response):
    headers = response.headers
    lengths = headers.get_all("Content-Length", [])
    transfers = headers.get_all("Transfer-Encoding", [])
    if (headers.defects or not 200 <= response.status < 600
            or len(lengths) > 1 or lengths and not re.fullmatch("[0-9]{1,20}", lengths[0])
            or transfers and (lengths or len(transfers) != 1 or not response.chunked)):
        raise Unavailable("malformed HTTP response")
    expected = response.length
    if expected is not None and expected > LIMIT:
        raise Unavailable("response size limit exceeded (64 KiB)")
    data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise Unavailable("response size limit exceeded (64 KiB)")
    if expected is not None and len(data) != expected:
        raise Unavailable("malformed HTTP response (truncated body)")
    return data


def select_json(data, rules):
    try:
        value = structured(data)
    except (ValueError, RecursionError):
        raise Unavailable("invalid or unsupported JSON response") from None
    if "fields" in rules:
        if not isinstance(value, dict):
            raise Unavailable("fields requires a JSON object")
        return {name: value[name] for name in rules["fields"] if name in value}
    if "ignore_json" in rules:
        if not isinstance(value, dict):
            raise Unavailable("ignore_json requires a JSON object")
        for name in rules["ignore_json"]:
            if isinstance(value.pop(name, None), (list, dict)):
                raise Unavailable("ignore_json only accepts scalar fields")
        if not value:
            raise Unavailable("ignore_json must retain a field")
    return value


def expired(signum, frame):
    raise TimeoutError


def request(port, step, end):
    remaining = end - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    client = HTTPConnection("127.0.0.1", port, timeout=remaining)
    client.response_class = Response
    # Socket timeouts alone reset with every read, including a slow trickle.
    signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        payload = encode(step["json"]) if "json" in step else None
        client.request(step["method"], step["path"], payload,
                       {"Content-Type": "application/json", "Connection": "close"})
        with client.getresponse() as response:
            if 300 <= response.status < 400 and response.status != 304:
                raise Unavailable("HTTP redirect rejected")
            data = read_body(response)
            result = {"status": response.status}
            rules = step.get("response", {})
            if "headers" in rules:
                result["headers"] = {name.lower(): response.headers.get_all(name, [])
                                     for name in rules["headers"]}
            if rules.get("body") == "json":
                result["json"] = select_json(data, rules)
            elif rules.get("body") == "text":
                result["text"] = data.decode()
            return result
    except UnicodeDecodeError:
        raise Unavailable("expected a UTF-8 response") from None
    except TimeoutError:
        raise
    except (HTTPException, ValueError):
        raise Unavailable("malformed HTTP response") from None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        client.close()
