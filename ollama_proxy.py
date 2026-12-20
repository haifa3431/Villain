import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from dotenv import load_dotenv

load_dotenv()

OLLAMA_UPSTREAM_URL = os.getenv("OLLAMA_UPSTREAM_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_PROXY_TOKEN = os.getenv("OLLAMA_PROXY_TOKEN", "")
PROXY_HOST = "127.0.0.1"
PROXY_PORT = 11435
MAX_REQUEST_BYTES = 1024 * 1024
ALLOWED_ENDPOINTS = {
    ("GET", "/api/tags"),
    ("POST", "/api/chat"),
    ("POST", "/api/generate"),
}


class OllamaProxyHandler(BaseHTTPRequestHandler):
    server_version = "GifskOllamaProxy/1"
    sys_version = ""

    def do_GET(self):
        self._proxy_request()

    def do_POST(self):
        self._proxy_request()

    def _proxy_request(self):
        expected_auth = f"Bearer {OLLAMA_PROXY_TOKEN}".encode("utf-8")
        actual_auth = self.headers.get("Authorization", "").encode("utf-8")
        if not hmac.compare_digest(actual_auth, expected_auth):
            self._send_json(401, {"error": "Unauthorized"})
            return

        path = urlsplit(self.path).path
        if (self.command, path) not in ALLOWED_ENDPOINTS:
            self._send_json(404, {"error": "Not found"})
            return

        body = None
        if self.command == "POST":
            try:
                body_size = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._send_json(411, {"error": "Content-Length is required"})
                return
            if body_size < 0 or body_size > MAX_REQUEST_BYTES:
                self._send_json(413, {"error": "Request body is too large"})
                return
            body = self.rfile.read(body_size)
            if len(body) != body_size:
                self._send_json(400, {"error": "Incomplete request body"})
                return

        request = Request(
            f"{OLLAMA_UPSTREAM_URL}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method=self.command,
        )
        try:
            with urlopen(request, timeout=180) as response:
                self._send_response(response.status, response.read(), response.headers.get("Content-Type"))
        except HTTPError as exc:
            self._send_response(exc.code, exc.read(), exc.headers.get("Content-Type"))
        except (URLError, TimeoutError) as exc:
            reason = exc.reason if isinstance(exc, URLError) else "request timed out"
            self._send_json(502, {"error": f"Ollama is unavailable: {reason}"})

    def _send_json(self, status, value):
        self._send_response(status, json.dumps(value).encode("utf-8"), "application/json")

    def _send_response(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type or "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main():
    if len(OLLAMA_PROXY_TOKEN) < 32:
        raise SystemExit("Set OLLAMA_PROXY_TOKEN to a random secret of at least 32 characters.")

    server = ThreadingHTTPServer((PROXY_HOST, PROXY_PORT), OllamaProxyHandler)
    print(f"Authenticated Ollama proxy listening on http://{PROXY_HOST}:{PROXY_PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping authenticated Ollama proxy.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
