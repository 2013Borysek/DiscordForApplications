import discord


async def send_text(channel, text):
    """Send a regular text message, including Unicode emoji."""
    return await channel.send(text)


async def get_messages(channel, limit=None):
    """Fetch message history oldest-first. None means all messages available to the bot."""
    messages = []
    async for message in channel.history(limit=limit, oldest_first=True):
        messages.append(message)
    return messages


def format_message(message):
    """Format a Discord message for display in the chat window."""
    content = message.content or ""

    if message.attachments:
        attachment_text = " ".join(
            f"[Załącznik: {attachment.filename}]"
            for attachment in message.attachments
        )
        content = f"{content} {attachment_text}".strip()

    if message.stickers:
        sticker_text = " ".join(
            f"[Naklejka: {sticker.name}]"
            for sticker in message.stickers
        )
        content = f"{content} {sticker_text}".strip()

    if not content:
        content = "[Wiadomość bez tekstu]"

    timestamp = message.created_at.strftime("%Y-%m-%d %H:%M")
    return f"[{timestamp}] {message.author}: {content}"
