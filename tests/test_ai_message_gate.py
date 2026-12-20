import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import discord

from ai_message import is_ai_target_message


class AIMentionGateTests(unittest.TestCase):
    def setUp(self):
        self.gifsk = SimpleNamespace(id=100, mention="<@100>")

    def make_message(self, *, is_bot, content="", mentions=(), reference=None):
        return SimpleNamespace(
            author=SimpleNamespace(bot=is_bot),
            content=content,
            mentions=list(mentions),
            reference=reference,
        )

    def test_other_bot_mention_triggers_ai(self):
        message = self.make_message(is_bot=True, mentions=[self.gifsk])
        self.assertTrue(is_ai_target_message(message, self.gifsk))

    def test_other_bot_raw_mention_triggers_without_parsed_mentions(self):
        message = self.make_message(is_bot=True, content="<@100> hello")
        self.assertTrue(is_ai_target_message(message, self.gifsk))

    def test_other_bot_reply_to_gifsk_triggers_ai(self):
        referenced_message = Mock(spec=discord.Message)
        referenced_message.author = SimpleNamespace(id=self.gifsk.id)
        message = self.make_message(
            is_bot=True,
            content="Follow-up",
            reference=SimpleNamespace(resolved=referenced_message),
        )
        self.assertTrue(is_ai_target_message(message, self.gifsk))

    def test_other_bot_name_only_does_not_trigger_ai(self):
        message = self.make_message(is_bot=True, content="Hey Gifsk")
        self.assertFalse(is_ai_target_message(message, self.gifsk))

    def test_user_name_mention_still_triggers_ai(self):
        message = self.make_message(is_bot=False, content="Hey Gifsk")
        self.assertTrue(is_ai_target_message(message, self.gifsk))


if __name__ == "__main__":
    unittest.main()
