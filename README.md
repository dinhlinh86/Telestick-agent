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

## One-sticker automatic reply

Enable only a trusted private chat using the supported config command:

```sh
hermes config set plugins.entries.telestick-agent.settings.auto_reply_chat_ids '["YOUR_TRUSTED_DM_ID"]'
```

The value must be a list, not a scalar. Automatic replies require a private human sender whose ID matches both raw chat and normalized source, plus a positive live gateway authorization decision. Missing authorization support fails closed. Groups/bots cannot trigger automatic sends.

For opted-in authorized stickers, the supported hook result `action: skip` suppresses the LLM turn, including duplicates and failures. There is no assistant emoji fallback. Message identity prefers the raw Telegram message ID, then the normalized event ID. A mode-0600 reservation is locked, atomically replaced, and file/directory-synced before sending. Corrupt state is preserved and blocks sends. Timeouts, API failures and pending reservations never retry automatically: this is at-most-once, not guaranteed delivery. The transport refuses redirects. Keep each bot's catalog/state separate.

## Same-set response selection

For every authorized opted-in sticker, selection is restricted to its exact incoming `set_name`, never a fixed or unrelated pack. The 200 canonical emoji inputs have broad basic emotional, gesture, heart, greeting, celebration and comfort candidates (see `EMOJI_RESPONSES.json`). Variation selectors and skin tones normalize; ZWJ sequences remain intact. A different sticker with the same emoji is permitted. Both incoming file ID and unique ID are excluded from candidate replies. Avoid the latest reserved response when another choice exists.

If the input emoji is unknown, set name is missing, or no suitable different sticker exists in that same set, send the original file ID once. This supersedes the previous skip-on-missing-target rule. No cross-set fallback and no LLM fallback.

After private-human authorization and a durable message reservation, a missing/partial set is acquired with `getStickerSet`. Observed stickers alone never imply completeness. A separate `.sets.json` cache tracks complete fetches for 24 hours and failures/in-flight lookups for 5 minutes (Telegram retry-after extends this up to 24 hours); at most 256 set metadata entries are retained. Cache and reservation locks are released during network calls. Concurrent events use existing catalog entries or echo while a lookup is in flight. Metadata errors preserve the catalog; missing choices echo. The token comes only from the active process environment and redirects are refused. The explicit lookup tool safely populates records but does not itself certify the lazy cache; the first auto event can fetch once more.

On-disk updates do not prove runtime reload. No restart is performed by this change; the running gateway must load the updated plugin at a separately approved reload.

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
