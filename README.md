# Telestick-agent

Hermes plugin for incoming Telegram sticker metadata, private catalogs and exact sends. No core patches, monkeypatches, extra polling or webhooks.

## Install

```sh
hermes plugins install https://github.com/dinhlinh86/Telestick-agent
hermes plugins doctor telestick-agent --ci
```

Restart Hermes/gateway when convenient to load it into the running process; a fresh session exposes new tools. Installing or running doctor does **not** prove live inbound delivery. Do not restart a busy gateway without approval.

Credentials come only from the active Hermes process environment (`TELEGRAM_BOT_TOKEN`), loaded by Hermes from the active profile's secret environment. The plugin never loads a global `.env`. Catalog defaults to `$HERMES_HOME/data/telegram-stickers.json` (normal default profile: `~/.hermes/data/telegram-stickers.json`). Existing dictionary/list catalogs remain readable. `TELESTICK_CATALOG_PATH` is an optional override; plugin `catalog_path` setting takes precedence.

## Incoming stickers

Supported `pre_gateway_dispatch` hook reads `event.raw_message.sticker` after Telegram adapter processing and appends actual `set_name`, `file_id`, `file_unique_id`, emoji, type and animation/video flags. This restores metadata even when the core animated-sticker text is only an emoji placeholder. No visual interpretation is inferred.

**This hook runs before gateway authorization.** Metadata rewriting never bypasses gateway auth. Automatic persistence is opt-in via a separate explicit chat allowlist; unknown chats never write the catalog. Choose only trusted chats (all senders in an allowed group can contribute). Example in active profile `config.yaml`:

```yaml
plugins:
  entries:
    telestick-agent:
      enabled: true
      settings:
        catalog_chat_ids: ["YOUR_TRUSTED_CHAT_ID"]
        catalog_path: ""  # active profile default
```

Catalog writes use POSIX file locking, atomic replace, mode 0600 and deduplication by unique ID; full send IDs refresh. Corrupt catalogs are not overwritten. Persistence failure does not block incoming messages: metadata says `catalog_saved: false`. Catalogs store sticker metadata only, not users, messages or tokens. POSIX/Linux/macOS required for writes.

## Tools

- `telegram_lookup_sticker_set(set_name)`: `getStickerSet` with exact short name, safe catalog merge; no sends.
- `telegram_list_stickers(set_name?, emoji?, file_unique_id?, offset?, limit?)`: paginated local lookup including send IDs.
- `telegram_send_sticker(chat_id, file_id)` sends the exact received sticker without needing a catalog. Alternatively use unique ID or an unambiguous emoji/set filter. Ambiguity fails instead of picking a random sticker.
- `telegram_send_sticker_batch(chat_id, set_name?, emojis?, count?)`: maximum ten; stops on failure and reports prior results.

All sends require an explicit destination; no home-channel fallback. Only `ok: true` means success. Exceptions are sanitized and HTTP redirects are refused. IDs are bot-specific; use separate profile catalogs when changing bots. Do not print full IDs or credentials in chat.

Bundled skill: `telestick-agent:telegram-sticker-reader` (registered from package data, also included in wheels).

## Verification

```sh
python -m unittest discover -s tests -v
python -m compileall -q telestick_agent
hermes plugins doctor . --ci
```

Unit tests use synthetic events and mocked HTTP, not live Telegram delivery. After an approved gateway restart, send one sticker yourself and verify the model sees its real set name and `catalog_saved: true`; confirm the corresponding catalog record. No competing `getUpdates` consumer should ever be started.

License: MIT.
