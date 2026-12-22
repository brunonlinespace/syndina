"""Explicit user-selected enclosure transfers; no transcoding or auto-download."""
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit
import os
import re
import tempfile

from .feed_engine import FetchError, check_cancel, iter_bytes, new_session, open_response, validate_url

MAX_ENCLOSURE_BYTES = 2 * 1024**3
WINDOWS_RESERVED = {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}


@dataclass(frozen=True)
class Download:
    url: str
    path: str
    size: int


def filename_for(url, fallback='enclosure'):
    name = unquote(urlsplit(validate_url(url)).path.rsplit('/', 1)[-1])
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', '_', name).strip(' .')
    if not name or name in ('.','..'):
        name = fallback
    stem, suffix = os.path.splitext(name)
    if stem.split('.')[0].upper() in WINDOWS_RESERVED:
        stem = '_' + stem
    suffix = suffix[:20]
    stem = stem.strip(' .')[:120] or fallback
    # Bound encoded filename too for non-ASCII filesystem components.
    while len((stem + suffix).encode('utf-8')) > 180:
        stem = stem[:-1] or fallback
    return stem + suffix


def publish_temp(temp, folder, name):
    """Publish without clobbering any existing filename, including concurrent jobs."""
    stem, suffix = os.path.splitext(name)
    for counter in range(10000):
        target = folder / (name if not counter else f'{stem}-{counter}{suffix}')
        try:
            os.link(temp, target)
            return target
        except FileExistsError:
            continue
        except OSError:
            # Some removable filesystems lack hardlinks; reserve exclusively and
            # replace only our own reservation with the completed same-dir file.
            try:
                fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                continue
            os.close(fd)
            try:
                os.replace(temp, target)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
            return target
    raise FetchError('Too many filename collisions.')


def download_enclosure(url, folder, *, timeout=15, cancel=None, progress=None,
                       maximum=MAX_ENCLOSURE_BYTES, session_factory=None):
    url = validate_url(url)
    check_cancel(cancel)
    folder = Path(folder).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with (session_factory or new_session)() as session:
            response, final_url = open_response(session, url, timeout, cancel, accept='*/*')
            with response:
                fd, tempname = tempfile.mkstemp(prefix='.felina-', suffix='.part', dir=folder)
                temp = Path(tempname)
                count = 0
                with os.fdopen(fd, 'wb') as stream:
                    for chunk in iter_bytes(response, maximum, cancel, progress):
                        stream.write(chunk)
                        count += len(chunk)
                    stream.flush()
                    os.fsync(stream.fileno())
                check_cancel(cancel)
                result = publish_temp(temp, folder, filename_for(final_url))
                return Download(url, str(result), count)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
