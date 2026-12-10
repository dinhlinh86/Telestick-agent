"""Telestick Agent Hermes plugin."""

from .tools import send_sticker, send_sticker_batch


def register(ctx):
    ctx.register_tool(
        name="telegram_send_sticker",
        toolset="messaging",
        schema={
            "name": "telegram_send_sticker",
            "description": "Send one saved Telegram sticker by emoji or file_unique_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "emoji": {"type": "string", "description": "Emoji identifying the saved sticker."},
                    "file_unique_id": {"type": "string"},
                    "chat_id": {"type": "string", "description": "Telegram chat ID."},
                },
                "additionalProperties": False,
            },
        },
        handler=send_sticker,
    )
    ctx.register_tool(
        name="telegram_send_sticker_batch",
        toolset="messaging",
        schema={
            "name": "telegram_send_sticker_batch",
            "description": "Send several saved Telegram stickers, optionally filtered by emoji.",
            "parameters": {
                "type": "object",
                "properties": {
                    "emojis": {"type": "array", "items": {"type": "string"}},
                    "count": {"type": "integer", "minimum": 1, "maximum": 10},
                    "chat_id": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        handler=send_sticker_batch,
    )
