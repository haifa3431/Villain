import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import ollama_proxy


class MockOllamaHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"models": [{"name": "qwen3:8b"}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


class OllamaProxyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.token = "test-token-with-more-than-32-characters"
        cls.original_token = ollama_proxy.OLLAMA_PROXY_TOKEN
        cls.original_upstream = ollama_proxy.OLLAMA_UPSTREAM_URL
        ollama_proxy.OLLAMA_PROXY_TOKEN = cls.token

        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), MockOllamaHandler)
        cls.upstream_thread = threading.Thread(target=cls.upstream.serve_forever, daemon=True)
        cls.upstream_thread.start()
        ollama_proxy.OLLAMA_UPSTREAM_URL = (
            f"http://127.0.0.1:{cls.upstream.server_address[1]}"
        )

        cls.proxy = ThreadingHTTPServer(("127.0.0.1", 0), ollama_proxy.OllamaProxyHandler)
        cls.proxy_thread = threading.Thread(target=cls.proxy.serve_forever, daemon=True)
        cls.proxy_thread.start()
        cls.proxy_url = f"http://127.0.0.1:{cls.proxy.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.proxy.shutdown()
        cls.proxy.server_close()
        cls.upstream.shutdown()
        cls.upstream.server_close()
        ollama_proxy.OLLAMA_PROXY_TOKEN = cls.original_token
        ollama_proxy.OLLAMA_UPSTREAM_URL = cls.original_upstream

    def test_requires_bearer_token(self):
        request = Request(f"{self.proxy_url}/api/tags")
        with self.assertRaises(HTTPError) as error:
            urlopen(request, timeout=5)
        self.assertEqual(error.exception.code, 401)

    def test_forwards_authorized_model_list_request(self):
        request = Request(
            f"{self.proxy_url}/api/tags",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
        self.assertEqual(result["models"][0]["name"], "qwen3:8b")

    def test_forwards_authorized_chat_request(self):
        payload = json.dumps(
            {
                "model": "qwen3:8b",
                "messages": [{"role": "user", "content": "Hello."}],
                "stream": False,
            }
        ).encode("utf-8")
        request = Request(
            f"{self.proxy_url}/api/chat",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
        self.assertEqual(result["model"], "qwen3:8b")

    def test_injects_local_personality_into_chat_system_message(self):
        payload = json.dumps(
            {
                "model": "qwen3:8b",
                "messages": [
                    {"role": "system", "content": "You are Gifsk."},
                    {"role": "user", "content": "Hello."},
                ],
            }
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            personality_file = Path(directory) / "ai_personality.txt"
            personality_file.write_text("Be extra playful.", encoding="utf-8")
            request = Request(
                f"{self.proxy_url}/api/chat",
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with patch.object(ollama_proxy, "PERSONALITY_FILE", personality_file):
                with urlopen(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))

        self.assertIn("You are Gifsk.", result["messages"][0]["content"])
        self.assertIn("Be extra playful.", result["messages"][0]["content"])
        self.assertEqual(result["messages"][1]["content"], "Hello.")

    def test_adds_system_message_when_request_has_none(self):
        payload = json.dumps(
            {"model": "qwen3:8b", "messages": [{"role": "user", "content": "Hello."}]}
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            personality_file = Path(directory) / "ai_personality.txt"
            personality_file.write_text("Be playful.", encoding="utf-8")
            with patch.object(ollama_proxy, "PERSONALITY_FILE", personality_file):
                result = json.loads(ollama_proxy.add_local_personality(payload))

        self.assertEqual(result["messages"][0], {"role": "system", "content": "Be playful."})
        self.assertEqual(result["messages"][1]["role"], "user")

    def test_missing_personality_file_preserves_chat_request(self):
        payload = b'{"model":"qwen3:8b","messages":[]}'
        with tempfile.TemporaryDirectory() as directory:
            personality_file = Path(directory) / "missing-personality.txt"
            with patch.object(ollama_proxy, "PERSONALITY_FILE", personality_file):
                result = ollama_proxy.add_local_personality(payload)
        self.assertEqual(result, payload)

    def test_rejects_unneeded_ollama_endpoint(self):
        request = Request(
            f"{self.proxy_url}/api/version",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request, timeout=5)
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
