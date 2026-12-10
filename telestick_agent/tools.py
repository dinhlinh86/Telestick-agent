"""Telegram sticker tools: direct Bot API, no LLM or browser loop."""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def _catalog_path(args: dict, kwargs: dict) -> Path:
    path = kwargs.get("catalog_path") or os.environ.get("TELESTICK_CATALOG_PATH") or "~/.hermes/data/telegram-stickers.json"
    return Path(path).expanduser()


def _chat_id(args: dict, kwargs: dict) -> str:
    return str(args.get("chat_id") or kwargs.get("default_chat_id") or os.environ.get("TELEGRAM_HOME_CHANNEL") or "")


def _load_catalog(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.values()) if isinstance(data, dict) else list(data)


def _send(token: str, chat_id: str, file_id: str) -> dict:
    body = urlencode({"chat_id": chat_id, "sticker": file_id}).encode()
    req = Request(f"https://api.telegram.org/bot{token}/sendSticker", data=body, method="POST")
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def send_sticker(args: dict, **kwargs) -> str:
    try:
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = _chat_id(args, kwargs)
        if not token or not chat_id:
            return json.dumps({"success": False, "error": "TELEGRAM_BOT_TOKEN and chat_id are required"})
        entries = _load_catalog(_catalog_path(args, kwargs))
        key = args.get("file_unique_id")
        emoji = args.get("emoji")
        matches = [x for x in entries if (key and x.get("file_unique_id") == key) or (emoji and x.get("emoji") == emoji)]
        if not matches or not matches[0].get("file_id"):
            return json.dumps({"success": False, "error": "sticker not found in catalog"})
        result = _send(token, chat_id, matches[0]["file_id"])
        return json.dumps({"success": bool(result.get("ok")), "emoji": matches[0].get("emoji"), "message_id": result.get("result", {}).get("message_id"), "error": result.get("description")})
    except Exception as exc:
        return json.dumps({"success": False, "error": type(exc).__name__})


def send_sticker_batch(args: dict, **kwargs) -> str:
    try:
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = _chat_id(args, kwargs)
        if not token or not chat_id:
            return json.dumps({"success": False, "error": "TELEGRAM_BOT_TOKEN and chat_id are required"})
        entries = _load_catalog(_catalog_path(args, kwargs))
        emojis = args.get("emojis") or []
        selected = [x for x in entries if not emojis or x.get("emoji") in emojis]
        selected = selected[: max(1, min(int(args.get("count", 3)), 10))]
        results = []
        for item in selected:
            result = _send(token, chat_id, item["file_id"])
            results.append({"emoji": item.get("emoji"), "success": bool(result.get("ok")), "message_id": result.get("result", {}).get("message_id")})
        return json.dumps({"success": bool(results) and all(x["success"] for x in results), "sent": results})
    except Exception as exc:
        return json.dumps({"success": False, "error": type(exc).__name__})
