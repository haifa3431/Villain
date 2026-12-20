import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_knowledge import (
    DuckDuckGoResultsParser,
    _host_is_allowed,
    _search_website,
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

    def test_duckduckgo_parser_extracts_result_and_allowlist_checks_host(self):
        parser = DuckDuckGoResultsParser()
        parser.feed(
            '<a class="result__a" href="https://duckduckgo.com/l/?uddg='
            'https%3A%2F%2Fdocs.example.com%2Fguide">A &amp; B</a>'
            '<a class="result__snippet">A short <b>reference</b>.</a>'
        )
        parser.close()

        self.assertEqual(len(parser.results), 1)
        self.assertEqual(parser.results[0]["title"], "A & B")
        self.assertEqual(parser.results[0]["url"], "https://docs.example.com/guide")
        self.assertEqual(parser.results[0]["snippet"], "A short reference.")
        self.assertTrue(_host_is_allowed(parser.results[0]["url"], ["example.com"]))
        self.assertFalse(_host_is_allowed("https://other.example/guide", ["example.com"]))

    def test_duckduckgo_rejection_is_reported_as_lookup_failure(self):
        class AcceptedForProcessingResponse:
            status = 202

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch("ai_knowledge.urlopen", return_value=AcceptedForProcessingResponse()):
            with self.assertRaisesRegex(OSError, "HTTP 202"):
                _search_website("current fact", "example.com")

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
