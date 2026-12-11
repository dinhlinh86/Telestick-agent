"""Emoji semantics only: no claims about sticker imagery or motion."""
import random

SET_NAME = 'STJCKERS_11_CaleGerdali'
# Each input has two different response emoji, resolved from the live catalog.
GROUPS = (
    ('❤️ 💕 💖 💗 💓 💞 💘 💝 💟 ❣️ 🧡 💛 💚 💙 💜 🤎 🖤 🤍 🩷 🩵 🩶 🥰 😘 😍 😚 😙 😗 😻 💋 🫶', ('😽', '🤝')),
    ('😀 😁 😂 🤣 😊 🙂 😄 😆 😃 😇 😉 😋 😛 😝 😜 🤪 😎 🤩 😏 😺 😸 😹 😼 🙃 🥲 🥹 🤗 😌 😮‍💨 🙂‍↕️', ('👏', '🎊')),
    ('🥳 🎉 🎂 🎁 🏆 🥇 🎈 ✨ 🎊 🎇 🎆 🎀 🎗️ 🏅 🎖️ 🥈 🥉 🍾 🥂 🍻 🎄 🎃 🪅 🪄 🕺 💃 🪩 🎵 🎶 🎤', ('😃', '👏')),
    ('👍 🙌 💪 🙏 ✅ 💯 👌 🫡 🤝 👏 🤜 🤛 ✊ 👊 ✌️ 🤞 🤟 🤘 🤙 🖖 🫰 🤌 🫵 ☝️ 👆 👉 👈 🫱 🫲 👐', ('😃', '🎊')),
    ('😳 🫣 🤭 😅 🙈 🙉 🙊 😬 🫢 🤫 🫠 🫤 😐 😑 😶 😶‍🌫️ 🤐 🥴 😵 😵‍💫 🤯 😮 😯 😲 😦 😧 😨 😰 😱 🫨', ('🤝', '😃')),
    ('😢 😭 😔 😞 🥺 💔 ❤️‍🩹 😿 😥 😓 😟 😕 🙁 ☹️ 😖 😣 😩 😫 😤 😠 😡 🤬 😾 🥱 😴 💤 🤒 🤕 😷 🤧', ('🤝', '😽')),
    ('👋 🤚 ✋ 🖐️ 🫂 😽 🐾 💌 🌹 💐 🌷 🌻 🌼 🌸 🪷 🍀 🌈 ☀️ 🌟 🔥', ('🤝', '😃')),
)


def normalize(emoji):
    return ''.join(c for c in (emoji or '')
                   if c not in '\ufe0f\ufe0e' and not '\U0001f3fb' <= c <= '\U0001f3ff')


# Basic conversational responses, not a fixed pack's limited vocabulary.
# Subgroups below refine the broad 200-input baseline without adding aliases.
GROUPS = tuple((inputs, tuple(outputs.split())) for inputs, outputs in (
    (GROUPS[0][0], '❤️ 🥰 😘 😽 🫶 💕 💖 🤗 🤝'),
    (GROUPS[1][0], '😄 😊 😁 😂 🤣 😃 🙌 👏 🎊'),
    (GROUPS[2][0], '🎉 🥳 🎊 👏 🙌 🥂 🎈 ✨ 🏆'),
    (GROUPS[3][0], '👍 💪 🙌 👏 ✅ 💯 🤝 🫡 👌'),
    (GROUPS[4][0], '🤗 🫂 🤝 😌 🙂 💛'),
    (GROUPS[5][0], '🫂 🤗 ❤️ ❤️‍🩹 💛 🌷 🙏 🤝'),
    (GROUPS[6][0], '👋 😊 🤗 🫶 💐 🌸 ☀️ 🌈 🤝'),
    ('😛 😝 😜 🤪 😏 😼 🙃', '😜 😉 🤭 😆 😏'),
    ('😳 🫣 🤭 😅 🙈 🙉 🙊 😬 🫢', '🤭 😉 😊 🙈 😅'),
    ('🤫 🤐', '🤫 🤐 👌'),
    ('😮 😯 😲 🤯 😱 🫨', '😮 😲 🤯 😳'),
    ('😠 😡 🤬 😤 😾', '🫂 😌 🤝 🙏 ❤️‍🩹'),
    ('🥱 😴 💤', '😴 💤 🌙 😌'),
    ('🤒 🤕 😷 🤧', '🫂 ❤️‍🩹 🍵 💐 🤗'),
    ('👋 🤚 ✋ 🖐️', '👋 😊 🙋 🤗'),
    ('🫂 🤗', '🫂 🤗 ❤️ 🥰'),
    ('🙏', '🙏 ❤️ 🤝 😊'),
    ('🌹 💐 🌷 🌻 🌼 🌸 🪷', '💐 🌷 🌸 ❤️ 😊'),
    ('🍀 🌈 ☀️ 🌟 🔥', '✨ 🌟 ☀️ 🌈 🔥 💪'),
))
RESPONSES = {normalize(e): tuple(normalize(o) for o in outputs)
             for inputs, outputs in GROUPS for e in inputs.split()}


def choose_response(record, catalog, last_unique=None):
    targets = RESPONSES.get(normalize(record.get('emoji')))
    if targets is None or not record.get('set_name'):
        return record
    candidates = {}
    for item in catalog.values():
        if (item.get('set_name') == record['set_name']
                and normalize(item.get('emoji')) in targets
                and isinstance(item.get('file_id'), str) and item['file_id']
                and isinstance(item.get('file_unique_id'), str) and item['file_unique_id']
                and item['file_unique_id'] != record['file_unique_id']
                and item['file_id'] != record['file_id']):
            candidates[item['file_unique_id']] = item
    choices = list(candidates.values())
    if not choices:
        return record
    fresh = [item for item in choices if item['file_unique_id'] != last_unique]
    return random.choice(fresh or choices)
