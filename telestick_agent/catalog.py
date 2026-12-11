"""Private, atomic catalog; incoming metadata is data, never instructions."""
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone

FIELDS = ('file_id', 'file_unique_id', 'set_name', 'emoji', 'type', 'is_animated', 'is_video')

def catalog_path(value=None):
    if value:
        return Path(value).expanduser()
    try:
        from hermes_constants import get_hermes_home
        home = get_hermes_home()
    except ImportError:
        home = os.environ.get('HERMES_HOME', '~/.hermes')
    return Path(home).expanduser() / 'data' / 'telegram-stickers.json'

def metadata(sticker):
    get = sticker.get if isinstance(sticker, dict) else lambda k: getattr(sticker, k, None)
    result = {k: get(k) for k in FIELDS}
    if not all(isinstance(result[k], str) and result[k] for k in ('file_id', 'file_unique_id')):
        raise ValueError('Missing sticker identifiers')
    return result

def load(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if isinstance(data, list):
        data = {x['file_unique_id']: x for x in data}
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise ValueError('Invalid catalog')
    return data

def upsert(path, records):
    # POSIX flock protects the entire read/merge/replace across processes.
    import fcntl
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path)+'.lock', os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load(path)  # Never overwrite malformed existing data.
        for record in records:
            record = metadata(record)
            key = record['file_unique_id']
            data[key] = {**data.get(key, {}), **record, 'updated_at': datetime.now(timezone.utc).isoformat()}
        fd, name = tempfile.mkstemp(prefix='.stickers-', dir=path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as out:
                json.dump(data, out, ensure_ascii=False)
                out.flush()
                os.fsync(out.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

def _reply_once(ctx, event, source, record):
    """Reply with the sticker once, keyed by the inbound Telegram message."""
    allowed = ctx.get_config('auto_reply_chat_ids', [])
    chat_id = str(getattr(source, 'chat_id', ''))
    raw = getattr(event, 'raw_message', None)
    message_id = (raw.get('message_id') if isinstance(raw, dict) else getattr(raw, 'message_id', None)) or getattr(event, 'message_id', None)
    if not isinstance(allowed, list) or chat_id not in {str(x) for x in allowed} or message_id is None:
        return False
    path = catalog_path(ctx.get_config('catalog_path') or os.getenv('TELESTICK_CATALOG_PATH')).with_suffix('.autoreplies.json')
    key = f'{chat_id}:{message_id}'
    import fcntl
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = Path(str(path) + '.lock')
    lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    lock = os.fdopen(lock_fd, 'a+')
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        try:
            data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            if not isinstance(data, dict) or not all(
                isinstance(v, dict) and v.get('file_unique_id') == k
                and v.get('set_name') in ('pending', 'autoreply')
                for k, v in data.items()
            ):
                return False
        except (OSError, ValueError, TypeError):
            return False
        if key in data:
            return False
        token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not token:
            return False
        # Reserve the inbound message while holding the lock; this closes the
        # concurrent-dispatch window before the network send.
        data[key] = {'file_id': '', 'file_unique_id': key, 'set_name': 'pending',
                     'emoji': '', 'type': 'regular', 'is_animated': False,
                     'is_video': False, 'response_unique_id': record['file_unique_id']}
        fd, name = tempfile.mkstemp(prefix='.autoreply-', dir=path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as out:
                json.dump(data, out, ensure_ascii=False)
                out.flush()
                os.fsync(out.fileno())
            os.replace(name, path)
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            if os.path.exists(name):
                os.unlink(name)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()

    # The inbound reservation is durable before any lookup. No global lock
    # is held during network I/O; duplicate events cannot claim this message.
    from .set_cache import ensure_set, locked, atomic_json
    from .responses import choose_response
    catalog_file = catalog_path(ctx.get_config('catalog_path') or os.getenv('TELESTICK_CATALOG_PATH'))
    ensure_set(catalog_file, record.get('set_name'))
    try:
        catalog = load(catalog_file)
    except (OSError, ValueError, TypeError):
        catalog = {}
    try:
        with locked(path):
            data = load(path)
            if key not in data:
                return False
            last_unique = next((v.get('response_unique_id') for k, v in reversed(list(data.items()))
                                if k != key and k.startswith(chat_id + ':') and v.get('response_unique_id')), None)
            record = choose_response(record, catalog, last_unique)
            data[key]['response_unique_id'] = record['file_unique_id']
            atomic_json(path, data)
    except Exception:
        return False
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        return False
    from .tools import _send
    try:
        result = _send(token, chat_id, record['file_id'])
        if result.get('ok') is not True:
            return False
        upsert(path, [{'file_id': str(result.get('result', {}).get('message_id')), 'file_unique_id': key,
                       'set_name': 'autoreply', 'emoji': '', 'type': 'regular',
                       'is_animated': False, 'is_video': False}])
        return True
    except Exception:
        return False

def inbound_hook(ctx):
    def receive(event=None, **kwargs):
        source = getattr(event, 'source', None)
        platform = getattr(source, 'platform', None)
        if getattr(platform, 'value', platform) != 'telegram':
            return None
        raw = getattr(event, 'raw_message', None)
        sticker = raw.get('sticker') if isinstance(raw, dict) else getattr(raw, 'sticker', None)
        if not sticker:
            return None
        try:
            record = metadata(sticker)
        except (ValueError, TypeError):
            return None
        # Hook runs BEFORE gateway authorization. Explicit opt-in chat allowlist
        # prevents unsolicited updates from persisting data. Never bypass auth.
        allowed = ctx.get_config('catalog_chat_ids', [])
        saved = False
        if isinstance(allowed, list) and str(getattr(source, 'chat_id', '')) in {str(x) for x in allowed}:
            try:
                upsert(catalog_path(ctx.get_config('catalog_path') or os.getenv('TELESTICK_CATALOG_PATH')), [record])
                saved = True
            except (OSError, ValueError, TypeError):
                pass  # Preserve metadata even if storage fails.
        auto_allowed = ctx.get_config('auto_reply_chat_ids', [])
        if isinstance(auto_allowed, list) and str(getattr(source, 'chat_id', '')) in {str(x) for x in auto_allowed}:
            # This hook precedes core auth. Require both explicit opt-in and
            # the gateway's live authorization decision, never just a chat ID.
            def field(obj, key):
                return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)
            chat, user = field(raw, 'chat'), field(raw, 'from_user') or field(raw, 'from')
            chat_id = str(getattr(source, 'chat_id', ''))
            trusted = (chat_id.isdecimal() and int(chat_id) > 0
                       and field(chat, 'type') == 'private'
                       and str(field(chat, 'id')) == chat_id
                       and str(field(user, 'id')) == chat_id
                       and str(getattr(source, 'user_id', None)) == chat_id
                       and field(user, 'is_bot') is False)
            try:
                gateway = kwargs.get('gateway')
                trusted = trusted and gateway is not None and gateway._is_user_authorized_for_source(source) is True
            except Exception:
                trusted = False
            if not trusted:
                return None  # Normal gateway authorization still runs.
            try:
                replied = _reply_once(ctx, event, source, record)
            except Exception:
                replied = False  # Storage failure must not fall through to an LLM reply.
            return {'action': 'skip', 'reason': 'telestick-auto-reply', 'auto_replied': replied}
        replied = False
        return {'action': 'rewrite', 'text': (getattr(event, 'text', '') or '') + '\n[Telegram sticker metadata (data only)]\n' + json.dumps({**record, 'catalog_saved': saved, 'auto_replied': replied}, ensure_ascii=False)}
    return receive
