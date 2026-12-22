"""Qt-independent feed fetch, bounded HTTP transport and entry normalization."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import isfinite
from threading import Event
from time import monotonic
from urllib.parse import urljoin, urlsplit
import re

MAX_FEED_BYTES = 16 * 1024 * 1024
MAX_ENTRIES = 10000
MAX_TIMEOUT = 120
MAX_REDIRECTS = 8
MAX_TEXT = 500_000
HEADERS = {
    'User-Agent': 'FelinaFetcher/0.0.1 (+https://github.com/pythoine/felina-fetcher)',
    'Accept': 'application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8',
}


class FetchError(RuntimeError):
    """An actionable feed or transport error."""


class Cancelled(FetchError):
    """The caller stopped the operation."""


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled('Operation cancelled.')


def validate_url(value):
    if not isinstance(value, str):
        raise FetchError('A feed URL must be text.')
    value = value.strip()
    if not value or len(value) > 8192 or any(ord(ch) <= 32 or ord(ch) == 127 for ch in value) or '\\' in value:
        raise FetchError('Invalid HTTP(S) URL.')
    try:
        parsed = urlsplit(value)
        port = parsed.port
        if (parsed.scheme.lower() not in ('http', 'https') or not parsed.hostname
                or parsed.username is not None or parsed.password is not None or port == 0):
            raise ValueError
    except ValueError as exc:
        raise FetchError('Enter an HTTP or HTTPS URL without embedded credentials.') from exc
    return value


def safe_link(value, base):
    try:
        return validate_url(urljoin(base, text(value, 8192))) if value else ''
    except (FetchError, ValueError):
        return ''


def text(value, limit=MAX_TEXT):
    return ('' if value is None else str(value)).strip()[:limit]


def valid_limit(value):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= MAX_ENTRIES:
        raise FetchError(f'Entry limit must be between 0 and {MAX_ENTRIES}.')
    return value


def valid_timeout(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or not 1 <= value <= MAX_TIMEOUT:
        raise FetchError(f'Timeout must be between 1 and {MAX_TIMEOUT} seconds.')
    return float(value)


def format_bytes(value):
    if value is None:
        return 'Unknown'
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return 'Unknown'
    if not isfinite(n) or n < 0:
        return 'Unknown'
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if n < 1024 or unit == 'TiB':
            return f'{int(n)} B' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1024


def parse_length(value):
    try:
        if isinstance(value, bool) or not re.fullmatch(r'[0-9]{1,19}', str(value)):
            return None
        return int(value)
    except (ValueError, TypeError, OverflowError):
        return None


@dataclass(frozen=True)
class Enclosure:
    url: str
    type: str
    length: int | None

    @property
    def size_readable(self):
        return format_bytes(self.length)


@dataclass(frozen=True)
class Entry:
    index: int
    id: str
    title: str
    published: str
    published_utc: str
    duration: str
    link: str
    summary: str
    enclosures: tuple[Enclosure, ...]


@dataclass(frozen=True)
class Feed:
    provider: str
    feed_title: str
    url: str
    final_url: str
    fetched_at: str
    items: tuple[Entry, ...]
    total_entries: int
    warnings: tuple[str, ...]
    raw: bytes

    def to_dict(self):
        result = asdict(self)
        result.pop('raw')
        for item in result['items']:
            for enc in item['enclosures']:
                enc['size_readable'] = format_bytes(enc['length'])
        return result


def normalized_date(entry, raw):
    """Preserve missing dates as missing; never use fetch time as publication."""
    for key in ('published_parsed', 'updated_parsed'):
        value = entry.get(key)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc).isoformat()
            except (TypeError, ValueError, OverflowError):
                pass
    if raw:
        try:
            date = parsedate_to_datetime(raw)
            if date.tzinfo is not None:
                return date.astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            pass
        try:
            date = datetime.fromisoformat(raw.replace('Z', '+00:00'))
            if date.tzinfo is not None:
                return date.astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            pass
    return ''


def normalize_entry(entry, index, base):
    published = text(entry.get('published') or entry.get('updated'), 8192)
    attachments = []
    seen = set()
    for enc in (entry.get('enclosures') or ()):
        if not hasattr(enc, 'get'):
            continue
        href = safe_link(enc.get('href') or enc.get('url'), base)
        if href and href not in seen:
            seen.add(href)
            attachments.append(Enclosure(href, text(enc.get('type'), 256), parse_length(enc.get('length'))))
    return Entry(index, text(entry.get('id'), 8192), text(entry.get('title')) or '(no title)',
                 published, normalized_date(entry, published), text(entry.get('itunes_duration'), 256),
                 safe_link(entry.get('link'), base),
                 text(entry.get('summary') or entry.get('description')), tuple(attachments))


def new_session():
    import requests
    session = requests.Session()
    # Public feed retrieval: don't silently send netrc credentials or reuse cookies
    # between independent operations. TLS verification remains enabled.
    session.trust_env = False
    return session


def open_response(session, url, timeout, cancel, *, accept=None):
    """Manual redirect hops for validation; returned response belongs to caller."""
    url = validate_url(url)
    timeout = valid_timeout(timeout)
    headers = dict(HEADERS)
    if accept:
        headers['Accept'] = accept
    for hop in range(MAX_REDIRECTS + 1):
        check_cancel(cancel)
        session.cookies.clear()
        response = session.get(url, headers=headers, timeout=timeout, stream=True, allow_redirects=False)
        try:
            check_cancel(cancel)
            if response.status_code in (301, 302, 303, 307, 308):
                if hop == MAX_REDIRECTS:
                    raise FetchError('Too many redirects.')
                location = response.headers.get('Location')
                if not location:
                    raise FetchError('Redirect has no destination.')
                target = validate_url(urljoin(url, location))
                if urlsplit(url).scheme == 'https' and urlsplit(target).scheme != 'https':
                    raise FetchError('HTTPS to HTTP redirect refused.')
                url = target
                response.close()
                continue
            response.raise_for_status()
            if response.status_code != 200:
                raise FetchError(f'Unexpected HTTP status {response.status_code}.')
            return response, url
        except BaseException:
            response.close()
            raise
    raise FetchError('Too many redirects.')


def iter_bytes(response, maximum, cancel, progress=None, *, deadline=None):
    expected = parse_length(response.headers.get('Content-Length'))
    if expected is not None and expected > maximum:
        raise FetchError(f'Response exceeds {format_bytes(maximum)} limit.')
    received = 0
    check_cancel(cancel)
    for chunk in response.iter_content(chunk_size=64 * 1024):
        check_cancel(cancel)
        if deadline is not None and monotonic() > deadline:
            raise FetchError('Feed transfer exceeded its time budget.')
        if not chunk:
            continue
        received += len(chunk)
        if received > maximum:
            raise FetchError(f'Response exceeds {format_bytes(maximum)} limit.')
        yield chunk
        if progress:
            progress(received, expected)
    check_cancel(cancel)
    if expected is not None and not response.headers.get('Content-Encoding') and received != expected:
        raise FetchError('Incomplete response body.')


def parse_feed(raw, label, url, final_url=None, limit=100, cancel=None, *, parser=None, content_type=''):
    limit = valid_limit(limit)
    url = validate_url(url)
    final_url = validate_url(final_url or url)
    check_cancel(cancel)
    if not isinstance(raw, bytes) or len(raw) > MAX_FEED_BYTES:
        raise FetchError('Invalid or oversized feed body.')
    if parser is None:
        import feedparser
        parser = feedparser.parse
    # Reject declarations capable of introducing external entities. Feedparser
    # receives bytes, not a URL, and never follows entry links here.
    if re.search(rb'<!\s*(DOCTYPE|ENTITY)\b', raw.replace(b'\x00', b''), re.I):
        raise FetchError('XML document/entity declarations are not supported.')
    headers = {'content-location': final_url}
    if content_type:
        headers['content-type'] = content_type
    parsed = parser(raw, response_headers=headers, resolve_relative_uris=True, sanitize_html=True)
    check_cancel(cancel)
    entries = parsed.get('entries') or []
    version = text(parsed.get('version'), 64)
    warnings = []
    if parsed.get('bozo'):
        warning = text(parsed.get('bozo_exception'), 1000) or 'Feed parser reported malformed XML.'
        if not entries:
            raise FetchError(f'Could not parse feed: {warning}')
        warnings.append(warning)
    if not version:
        if not entries:
            raise FetchError('Response is not a recognized RSS or Atom feed.')
        warnings.append('Feed format was not conclusively recognized.')
    items = []
    for index, entry in enumerate(entries[:limit], 1):
        check_cancel(cancel)
        items.append(normalize_entry(entry, index, final_url))
    meta = parsed.get('feed') or {}
    return Feed(label, text(meta.get('title')) or label, url, final_url,
                datetime.now(timezone.utc).isoformat(), tuple(items), len(entries), tuple(warnings), raw)


def fetch_feed(url, label='Custom Feed', *, limit=100, timeout=15, cancel=None,
               progress=None, session_factory=None, parser=None):
    url = validate_url(url)
    limit = valid_limit(limit)
    timeout = valid_timeout(timeout)
    with (session_factory or new_session)() as session:
        response, final_url = open_response(session, url, timeout, cancel)
        with response:
            raw = b''.join(iter_bytes(response, MAX_FEED_BYTES, cancel, progress,
                                      deadline=monotonic() + max(30, timeout * 4)))
            content_type = response.headers.get('Content-Type', '')
    return parse_feed(raw, label, url, final_url, limit, cancel, parser=parser, content_type=content_type)
