# v1.1.0 verification — 2026-12-10

- `python -m unittest discover -s tests -v`: 17 tests passed.
- `python -m compileall -q telestick_agent`: passed.
- `hermes plugins doctor . --ci`: passed runtime discovery, manifest parsing, import and registration; four tools and one hook.
- `git diff --check`: passed.
- Live Telegram batch: two stickers from `STJCKERS_11_CaleGerdali` delivered successfully; message IDs 1745 and 1746.
- Earlier live checks in the same chat: set lookup returned 42 entries; exact send succeeded; emoji lookup found the received video sticker.
- Live inbound evidence: the received video sticker included set name, full send identifier, unique identifier and video flags in the assistant context. `catalog_saved` was false. Automatic inbound persistence was therefore NOT verified live; trusted-chat persistence, deny-by-default and storage failure behavior were verified with synthetic unit tests only.

Added regression coverage: video metadata without an allowlist, storage failure preserving metadata, non-Telegram events, pagination/unique-ID filtering and credential-free local listing.

No production behavior or gateway configuration changed. No competing Telegram poller or gateway restart was used. Catalog data and credentials are excluded from this report and repository.
