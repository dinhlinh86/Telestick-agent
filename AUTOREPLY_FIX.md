# Auto-reply diagnosis and verification

## Evidence

- Before repair, `hermes config get plugins.entries.telestick-agent.settings.auto_reply_chat_ids` returned `Config key not set`. A filtered YAML read found no Telestick settings. Thus the effective default was `[]`, not an enabled allowlist. The reported interactive scalar entry was not present in the active default-profile config at inspection time; do not claim it was proven to be an integer.
- `hermes_cli/plugins_context.py:80-90` reads `plugins.entries.<id>.settings.<key>` (legacy `config` fallback). Set the supported key with `hermes config set ... '["YOUR_TRUSTED_DM_ID"]'`; verified YAML type is list.
- Previous `catalog.py` only checked event/source message IDs and always returned `action: rewrite`, even after sending. Rewrite continues to the LLM, causing the duplicate-reply opportunity. It also reset corrupt state and used redirect-following urllib directly.
- Current installed Hermes source `gateway/platforms/event.py:88` DOES define `MessageEvent.message_id`. Telegram `plugins/platforms/telegram/adapter.py:6471-6472` sets both raw_message and message_id. Therefore a missing runtime field is NOT established as the live root cause; raw-ID fallback is defensive compatibility, reproduced by a regression fixture without event.message_id.
- `gateway/run_inbound_hooks.py:127-163` explicitly documents and implements `action: skip` before LLM dispatch; this hook runs before authorization. Automatic sends therefore additionally require a matching private human identity and a positive gateway `_is_user_authorized_for_source` result. Missing/raising authorization fails closed. No core modifications.

## Changes

Authorized opted-in sticker events are consumed with skip on success, duplicates, pending/unknown outcomes and storage failures. Unauthorized/non-private/bot events are left to normal gateway dispatch without an automatic send. Existing catalog-only allowlist behavior is unchanged.

Reservations use cross-process flock, private atomic replacement, file and directory fsync before sending. Corrupt/malformed state is preserved. No retry on ambiguous or failed sends. Send transport reuses the existing redirect-refusing implementation. This provides at-most-once attempts, not guaranteed delivery.

## Verification

Baseline: 17 tests passed. First new raw-ID/skip regression failed (`rewrite != skip`). Authorization and corrupt-state regressions failed before their fixes; the durability test failed before directory fsync; invalid state shape failed before strict state validation.

Run `python3 -m unittest discover -s tests -v` for the full suite. Tests mock transport; none sends to Telegram. Concurrent test dispatches 32 duplicates across 8 threads and verifies one send, reservation existing before transport, mode 0600, and both syncs. Existing tests also exercise cross-process catalog locking.

No gateway restart, provider changes, core edits or git push performed. Live Telegram behavior has not been tested. Previously loaded plugin code cannot be assumed refreshed merely because files changed; parent/operator must arrange an approved reload separately. The previous auto_replied:false metadata itself proves old auto-reply code was loaded, not that a prior restart was missing.
