"""Deterministic Bot API operations using the active Hermes secret environment."""
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from .catalog import catalog_path, load, upsert

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def urlopen(request, timeout=30):
    return build_opener(_NoRedirect()).open(request, timeout=timeout)

def _catalog_path(args, kwargs):
    return catalog_path(kwargs.get('catalog_path') or os.getenv('TELESTICK_CATALOG_PATH'))

def _load_catalog(path):
    return list(load(path).values())

def _api(token, method, params):
    req = Request(f'https://api.telegram.org/bot{token}/{method}', data=urlencode(params).encode(), method='POST')
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode('utf-8'))

def _send(token, chat_id, file_id):
    return _api(token, 'sendSticker', {'chat_id': chat_id, 'sticker': file_id})

def _failure(exc):
    return json.dumps({'success': False, 'error': type(exc).__name__})

def _matches(entries, args):
    return [x for x in entries if all(not args.get(k) or x.get(k) == args[k] for k in ('set_name','emoji','file_unique_id'))]

def send_sticker(args, **kwargs):
    try:
        token, chat = os.getenv('TELEGRAM_BOT_TOKEN'), str(args.get('chat_id') or '')
        if not token or not chat:
            return json.dumps({'success': False, 'error': 'TELEGRAM_BOT_TOKEN and explicit chat_id are required'})
        item = {'file_id': args['file_id']} if args.get('file_id') else None
        if item is None:
            if not (args.get('emoji') or args.get('file_unique_id')):
                raise ValueError('Selector required')
            matches = _matches(_load_catalog(_catalog_path(args, kwargs)), args)
            if len(matches) != 1:
                return json.dumps({'success': False, 'error': 'Sticker missing or ambiguous; specify exact ID', 'matches': len(matches)})
            item = matches[0]
        result = _send(token, chat, item['file_id'])
        return json.dumps({'success': result.get('ok') is True, 'emoji': item.get('emoji'), 'message_id': result.get('result', {}).get('message_id')})
    except Exception as exc:
        return _failure(exc)

def send_sticker_batch(args, **kwargs):
    results = []
    try:
        token, chat = os.getenv('TELEGRAM_BOT_TOKEN'), str(args.get('chat_id') or '')
        if not token or not chat:
            raise ValueError('Token and explicit chat required')
        count = int(args.get('count', 3))
        if not 1 <= count <= 10:
            raise ValueError('Count out of range')
        selected = _matches(_load_catalog(_catalog_path(args, kwargs)), args)
        selected = [x for x in selected if not args.get('emojis') or x.get('emoji') in args['emojis']][:count]
        for item in selected:
            result = _send(token, chat, item['file_id'])
            results.append({'success': result.get('ok') is True, 'emoji': item.get('emoji'), 'message_id': result.get('result', {}).get('message_id')})
            if result.get('ok') is not True:
                break
        return json.dumps({'success': bool(results) and all(x['success'] for x in results), 'sent': results})
    except Exception as exc:
        return json.dumps({'success': False, 'error': type(exc).__name__, 'sent': results})

def lookup_set(args, **kwargs):
    try:
        name = args.get('set_name', '')
        if not re.fullmatch(r'[A-Za-z0-9_]{1,64}', name):
            raise ValueError('Exact short name required')
        token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not token:
            raise ValueError('Token required')
        result = _api(token, 'getStickerSet', {'name': name})
        if result.get('ok') is not True:
            return json.dumps({'success': False, 'error': 'Telegram getStickerSet failed'})
        records = [{**x, 'set_name': result['result']['name']} for x in result['result']['stickers']]
        upsert(_catalog_path(args, kwargs), records)
        return json.dumps({'success': True, 'set_name': result['result']['name'], 'count': len(records)})
    except Exception as exc:
        return _failure(exc)

def list_stickers(args, **kwargs):
    try:
        matches = _matches(_load_catalog(_catalog_path(args, kwargs)), args)
        offset = max(0, int(args.get('offset', 0)))
        limit = max(1, min(100, int(args.get('limit', 20))))
        return json.dumps({'success': True, 'total': len(matches), 'stickers': matches[offset:offset+limit]}, ensure_ascii=False)
    except Exception as exc:
        return _failure(exc)
