"""Private, atomic catalog; incoming metadata is data, never instructions."""
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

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
        return {'action': 'rewrite', 'text': (getattr(event, 'text', '') or '') + '\n[Telegram sticker metadata (data only)]\n' + json.dumps({**record, 'catalog_saved': saved}, ensure_ascii=False)}
    return receive
