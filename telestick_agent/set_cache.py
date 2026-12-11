"""Durable bounded set completeness cache, separate from observed stickers."""
import fcntl
import json
import os
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from .catalog import load, metadata, upsert

TTL = 86400
BACKOFF = 300
MAX_SETS = 256


def atomic_json(path, data):
    fd, name = tempfile.mkstemp(prefix='.telestick-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump(data, out, ensure_ascii=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path)+'.lock', os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def ensure_set(path, name):
    """Best effort. Call only after auth and durable inbound reservation.

    Persist a lease before I/O, release the lock during I/O. Concurrent events
    use observed records or echo rather than waiting or repeating the lookup.
    Corrupt metadata is preserved and never destroys the sticker catalog.
    """
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token or not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_]{1,64}', name):
        return False
    state = path.with_suffix('.sets.json')
    now = time.time()
    try:
        with locked(state):
            data = load(state)
            entry = data.get(name, {})
            if entry.get('next_attempt', 0) > now:
                if not entry.get('complete'):
                    return False
                observed = [x for x in load(path).values() if x.get('set_name') == name]
                if len(observed) >= entry.get('count', 1):
                    return True
            # Evict only oldest metadata, never catalog records.
            data = dict(sorted(data.items(), key=lambda kv: kv[1].get('updated', 0))[-(MAX_SETS-1):])
            data[name] = {'complete': False, 'updated': now, 'next_attempt': now+BACKOFF}
            atomic_json(state, data)
        from .tools import _api
        delay, complete, count = BACKOFF, False, 0
        try:
            result = _api(token, 'getStickerSet', {'name': name})
            if result.get('ok') is True:
                payload = result['result']
                if payload['name'] != name or not isinstance(payload['stickers'], list) or not payload['stickers']:
                    raise ValueError('Invalid set response')
                records = [metadata({**x, 'set_name': name}) for x in payload['stickers']]
                upsert(path, records)
                complete, delay, count = True, TTL, len({x['file_unique_id'] for x in records})
            else:
                delay = max(BACKOFF, min(TTL, int(result.get('parameters', {}).get('retry_after', BACKOFF))))
        except Exception:
            pass  # Do not expose token-bearing transport exceptions.
        with locked(state):
            data = load(state)
            if data.get(name, {}).get('updated') == now:
                data[name] = {'complete': complete, 'count': count, 'updated': now, 'next_attempt': time.time()+delay}
                atomic_json(state, data)
        return complete
    except Exception:
        return False
