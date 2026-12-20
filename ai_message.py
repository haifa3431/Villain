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


async def get_reply_thread_context(message, bot_user_id, max_messages=3):
    reference = message.reference
    current = reference.resolved if reference is not None else None
    channel_id = getattr(message.channel, "id", None)
    allowed_authors = {bot_user_id, message.author.id}
    seen_ids = set()
    context = []

    for _ in range(max_messages):
        if not isinstance(current, discord.Message) or current.id in seen_ids:
            break
        if current.author.id not in allowed_authors:
            break
        seen_ids.add(current.id)
        content = current.content.strip()
        if content:
            speaker = "Gifsk" if current.author.id == bot_user_id else "User"
            context.append(f"{speaker}: {content[:200]}")

        parent_reference = current.reference
        if parent_reference is None or parent_reference.message_id is None:
            break
        if (
            channel_id is not None
            and parent_reference.channel_id is not None
            and parent_reference.channel_id != channel_id
        ):
            break

        parent = parent_reference.resolved
        if not isinstance(parent, discord.Message):
            try:
                parent = await message.channel.fetch_message(parent_reference.message_id)
            except discord.HTTPException as exc:
                print(f"AI reply-thread context fetch failed: {type(exc).__name__}")
                break
        current = parent

    return list(reversed(context))
