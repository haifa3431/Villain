import re

import discord


def is_ai_target_message(message, bot_user):
    replied_to_bot = (
        message.reference is not None
        and isinstance(message.reference.resolved, discord.Message)
        and message.reference.resolved.author.id == bot_user.id
    )
    mentioned_directly = (
        bot_user in message.mentions
        or re.search(rf"<@!?{bot_user.id}>", message.content) is not None
    )
    mentioned_by_name = (
        not message.author.bot
        and re.search(r"\bgifsk\b", message.content, re.IGNORECASE) is not None
    )
    return mentioned_directly or replied_to_bot or mentioned_by_name
