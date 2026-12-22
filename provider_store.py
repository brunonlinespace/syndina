"""User-specific provider catalogue; the supplied catalogue is never modified."""
from pathlib import Path
import json
import os
import tempfile

from .feed_engine import FetchError, validate_url
from .provider_catalogue import STARTER_FEEDS

MAX_CONFIG_BYTES = 1024 * 1024


def validate_name(name):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 200 or any(ord(c) < 32 for c in name):
        raise FetchError('Provider name must be 1–200 printable characters.')
    return name.strip()


def load_personal(path):
    path = Path(path)
    if not path.exists():
        return {}
    try:
        with path.open('rb') as stream:
            payload = stream.read(MAX_CONFIG_BYTES + 1)
        if len(payload) > MAX_CONFIG_BYTES:
            raise FetchError('Saved provider file is too large.')
        data = json.loads(payload.decode('utf-8'))
        if not isinstance(data, dict):
            raise FetchError('Saved providers must be a JSON object.')
        return validate_mapping(data)
    except (OSError, ValueError, UnicodeError, FetchError) as exc:
        raise FetchError(f'Could not read saved providers at {path}: {exc}. File left untouched.') from exc


def validate_mapping(values):
    result = {}
    seen = set()
    for name, url in values.items():
        name = validate_name(name)
        if name.casefold() in seen:
            raise FetchError('Duplicate provider names (case-insensitive).')
        seen.add(name.casefold())
        result[name] = validate_url(url)
    return result


def atomic_write(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name + '-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def save_personal(path, values, *, expected=None):
    # Refuse a malformed or externally changed file rather than overwriting it.
    actual = load_personal(path)
    if expected is not None and actual != expected:
        raise FetchError('Saved providers changed on disk. Reopen the provider manager.')
    clean = validate_mapping(values)
    payload = (json.dumps(clean, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if len(payload) > MAX_CONFIG_BYTES:
        raise FetchError('Saved provider file is too large.')
    atomic_write(path, payload)
    return clean


def merged_providers(personal):
    result = {name.casefold(): (name, url) for name, url in STARTER_FEEDS.items()}
    for name, url in personal.items():
        result[name.casefold()] = (name, url)
    return dict(sorted(result.values(), key=lambda pair: pair[0].casefold()))


def resolve_provider(query, providers):
    query = query.strip()
    for name, url in providers.items():
        if name.casefold() == query.casefold():
            return name, url
    return 'Custom Feed', validate_url(query)
