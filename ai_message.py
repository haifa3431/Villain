import re

import discord


def is_ai_target_message(message, bot_user):
    replied_to_bot = (
        message.reference is not None
        and isinstance(message.reference.resolved, discord.Message)
        and message.reference.resolved.author.id == bot_user.id
    )
    mentioned_by_name = (
        not message.author.bot
        and re.search(r"\bgifsk\b", message.content, re.IGNORECASE) is not None
    )
    return bot_user in message.mentions or replied_to_bot or mentioned_by_name
