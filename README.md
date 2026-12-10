# Telestick-agent

A small Hermes Agent plugin for sending saved Telegram stickers directly through the Telegram Bot API. It avoids an LLM/browser loop for repetitive sticker sends.

## Features

- `telegram_send_sticker`: send by emoji or `file_unique_id`
- `telegram_send_sticker_batch`: send a filtered or representative batch
- Full `file_id` lookup from a JSON catalog
- Verifies Telegram `ok: true`
- No token or sticker IDs printed in normal output

## Install

Copy the repository into `~/.hermes/plugins/telestick-agent/`, then restart Hermes or run `/reload-plugins` where supported. Configure `TELEGRAM_BOT_TOKEN` in Hermes' secret environment and optionally set `TELESTICK_CATALOG_PATH`.

The bundled skill is under `skills/telegram-sticker-reader/`.

## Development

```bash
python -m compileall telestick_agent
```

## License

MIT
