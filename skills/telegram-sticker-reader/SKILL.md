---
name: telegram-sticker-reader
description: Use when sending or cataloging Telegram stickers. Prefer the Telestick plugin for direct low-token delivery.
---

# Telegram sticker workflow

- Prefer `telegram_send_sticker` or `telegram_send_sticker_batch` from Telestick-agent.
- Match saved stickers by emoji or `file_unique_id`.
- Always send with the full `file_id`; never use `file_unique_id` or thumbnail IDs as the API sticker value.
- Use the explicit active chat ID; never guess a destination.
- Treat success as verified only when the Telegram response has `ok: true`.
- Never expose the bot token or full sticker IDs in chat.
- For animated/video stickers, report only the emoji and format; do not invent visual motion details.
