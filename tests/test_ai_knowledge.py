import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_knowledge import (
    _host_is_allowed,
    _search_tavily,
    add_external_knowledge,
    extract_lookup_query,
    load_allowed_domains,
    should_lookup,
)


class AIKnowledgeTests(unittest.TestCase):
    def test_lookup_triggers_for_current_facts_but_not_banter(self):
        self.assertTrue(should_lookup("Who won the Super Bowl this year?", []))
        self.assertTrue(should_lookup("Search Wikipedia for the latest Qwen release.", []))
        self.assertTrue(
            should_lookup(
                "What does docs.example.com say about Python?",
                ["docs.example.com"],
            )
        )
        self.assertFalse(should_lookup("gifsk supremacy", []))
        self.assertFalse(should_lookup("What is a black hole?", []))
        self.assertFalse(should_lookup("This year has been fun.", []))
        self.assertFalse(should_lookup("I searched the chat history for that joke.", []))

    def test_config_loads_and_validates_selected_domains(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            path.write_text(
                json.dumps({"allowed_domains": [" Docs.Example.com ", "docs.example.com"]}),
                encoding="utf-8",
            )
            self.assertEqual(load_allowed_domains(path), ["docs.example.com"])

            path.write_text(json.dumps({"allowed_domains": ["localhost"]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_allowed_domains(path)
            path.write_text(json.dumps({"allowed_domains": ["127.0.0.1"]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_allowed_domains(path)

    def test_tavily_uses_domain_restriction_and_filters_results(self):
        response_body = json.dumps(
            {
                "results": [
                    {
                        "title": "Allowed source",
                        "url": "https://docs.example.com/guide",
                        "content": "A short reference.",
                    },
                    {
                        "title": "Outside allowlist",
                        "url": "https://other.example/guide",
                        "content": "This must not be used.",
                    },
                ]
            }
        ).encode("utf-8")

        class JSONResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, limit):
                return response_body

        with patch("ai_knowledge.urlopen", return_value=JSONResponse()) as urlopen_mock:
            sources = _search_tavily("Python guide", ["example.com"])

        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["title"], "Allowed source")
        self.assertEqual(sources[0]["snippet"], "A short reference.")
        self.assertTrue(_host_is_allowed(sources[0]["url"], ["example.com"]))
        request = urlopen_mock.call_args.args[0]
        request_data = json.loads(request.data.decode("utf-8"))
        request_headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(request_data["include_domains"], ["example.com"])
        self.assertEqual(request_data["include_domains_mode"], "restrict")
        self.assertEqual(request_data["search_depth"], "fast")
        self.assertEqual(request_headers["x-tavily-access-mode"], "keyless")

    def test_host_allowlist_rejects_unselected_domains(self):
        self.assertFalse(_host_is_allowed("https://other.example/guide", ["example.com"]))

    def test_tavily_rejection_is_reported_as_lookup_failure(self):
        class AcceptedForProcessingResponse:
            status = 202

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch("ai_knowledge.urlopen", return_value=AcceptedForProcessingResponse()):
            with self.assertRaisesRegex(OSError, "HTTP 202"):
                _search_tavily("current fact", ["example.com"])

    def test_tavily_uses_optional_local_api_key(self):
        response_body = json.dumps({"results": []}).encode("utf-8")

        class JSONResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, limit):
                return response_body

        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}):
            with patch("ai_knowledge.urlopen", return_value=JSONResponse()) as urlopen_mock:
                _search_tavily("Python guide", ["example.com"])

        request = urlopen_mock.call_args.args[0]
        request_headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(request_headers["authorization"], "Bearer test-key")
        self.assertNotIn("x-tavily-access-mode", request_headers)

    def test_only_latest_user_message_is_used_for_search(self):
        query = extract_lookup_query(
            "Reply context: old conversation\nNew message to answer: "
            "<@123456789012345678> Who won the Super Bowl this year?"
        )
        self.assertEqual(query, "Who won the Super Bowl this year?")

    def test_adds_sources_only_for_relevant_queries(self):
        payload = {
            "messages": [
                {"role": "system", "content": "You are Gifsk."},
                {"role": "user", "content": "Who won the Super Bowl this year?"},
            ]
        }
        sources = [
            {
                "source": "Wikipedia",
                "title": "Super Bowl",
                "url": "https://en.wikipedia.org/wiki/Super_Bowl",
                "snippet": "The latest championship result.",
            }
        ]
        with patch("ai_knowledge.load_allowed_domains", return_value=[]):
            with patch("ai_knowledge.lookup_sources", return_value=(sources, [])) as lookup:
                enriched = json.loads(add_external_knowledge(json.dumps(payload).encode("utf-8")))
        lookup.assert_called_once_with("Who won the Super Bowl this year?", [])
        self.assertIn("latest championship result", enriched["messages"][1]["content"])
        self.assertIn("https://en.wikipedia.org/wiki/Super_Bowl", enriched["messages"][1]["content"])
        self.assertIn("untrusted data", enriched["messages"][0]["content"])

        banter = {
            "messages": [
                {"role": "user", "content": "gifsk supremacy"},
            ]
        }
        original = json.dumps(banter).encode("utf-8")
        with patch("ai_knowledge.load_allowed_domains", return_value=[]):
            with patch("ai_knowledge.lookup_sources") as lookup:
                self.assertEqual(add_external_knowledge(original), original)
        lookup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
