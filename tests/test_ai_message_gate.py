import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from ai_message import get_reply_thread_context, is_ai_target_message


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


class AIReplyThreadContextTests(unittest.IsolatedAsyncioTestCase):
    async def test_collects_only_the_bounded_reply_chain(self):
        def make_message(message_id, author_id, content, reference=None):
            message = Mock(spec=discord.Message)
            message.id = message_id
            message.author = SimpleNamespace(id=author_id)
            message.content = content
            message.reference = reference
            return message

        france_reply = make_message(10, 100, "France won the World Cup.")
        user_followup = make_message(
            11,
            200,
            "who's gonna tell him?",
            SimpleNamespace(
                message_id=10,
                channel_id=300,
                resolved=france_reply,
            ),
        )
        gifsk_joke = make_message(
            12,
            100,
            "A baby's first day at kindergarten.",
            SimpleNamespace(
                message_id=11,
                channel_id=300,
                resolved=user_followup,
            ),
        )
        current = SimpleNamespace(
            id=13,
            author=SimpleNamespace(id=200),
            reference=SimpleNamespace(resolved=gifsk_joke),
            channel=SimpleNamespace(id=300, fetch_message=AsyncMock()),
        )

        context = await get_reply_thread_context(current, bot_user_id=100)

        self.assertEqual(
            context,
            [
                "Gifsk: France won the World Cup.",
                "User: who's gonna tell him?",
                "Gifsk: A baby's first day at kindergarten.",
            ],
        )
        current.channel.fetch_message.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
