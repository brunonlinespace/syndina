import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import feedparser
import requests

try:
    from feeder_feeds import FEEDER_POPULAR_FEEDS
except ImportError:
    FEEDER_POPULAR_FEEDS = {}

DEFAULT_FEEDS_FILE = Path("feeds.json")

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; PersonalRSSFetcher/1.1)",
    "Accept": (
        "application/rss+xml, application/atom+xml, "
        "application/xml, text/xml;q=0.9, */*;q=0.8"
    ),
}


def load_json_feeds(config_path: Path) -> dict[str, str]:
    """Load user-saved feeds from JSON if present and valid."""
    if not config_path.exists():
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Warning: could not read {config_path}: {exc}", file=sys.stderr)
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(k).strip(): str(v).strip()
        for k, v in data.items()
        if str(k).strip() and str(v).strip()
    }


def load_feeds(config_path: Path) -> dict[str, str]:
    """Combine the standalone Feeder catalog with user-saved JSON feeds."""
    feeds = dict(FEEDER_POPULAR_FEEDS)
    feeds.update(load_json_feeds(config_path))
    return feeds


def save_feed(config_path: Path, name: str, url: str) -> None:
    """Persist a custom feed into the JSON config file."""
    current = load_json_feeds(config_path)
    current[name.strip()] = url.strip()
    config_path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")


def fetch_feed(url: str, timeout: int = 15) -> feedparser.FeedParserDict:
    """Fetch raw XML with requests first so timeouts, headers, and status codes are explicit."""
    response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    if parsed.bozo:
        if not parsed.entries:
            raise RuntimeError(f"Failed to parse feed XML: {parsed.bozo_exception}")
        print(f"Warning: feed XML had parsing issues: {parsed.bozo_exception}", file=sys.stderr)
    return parsed


def format_bytes(num_bytes: str | int | float | None) -> str:
    """Convert enclosure byte length into a human-readable size string."""
    if num_bytes in (None, ""):
        return "unknown size"
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        return str(num_bytes)
    if size < 0:
        return "unknown size"
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def format_entry(entry: Any, index: int) -> dict[str, Any]:
    title = str(entry.get("title") or "(no title)").strip()
    link = str(entry.get("link") or "").strip()
    published = str(
        entry.get("published")
        or entry.get("updated")
        or datetime.now(timezone.utc).isoformat()
    ).strip()
    summary = str(entry.get("summary") or "").strip()
    duration = str(entry.get("itunes_duration") or "").strip()

    enclosures: list[dict[str, Any]] = []
    for enc in entry.get("enclosures") or []:
        href = str(enc.get("href") or "").strip()
        if not href:
            continue
        length = enc.get("length")
        enclosures.append(
            {
                "url": href,
                "type": str(enc.get("type") or "").strip(),
                "length": length,
                "size_readable": format_bytes(length),
            }
        )

    return {
        "index": str(index),
        "title": title,
        "published": published,
        "duration": duration,
        "link": link,
        "summary": summary,
        "enclosures": enclosures,
    }


def pick_provider(feeds: dict[str, str], config_path: Path) -> tuple[str, str]:
    """Interactive CLI selector for catalog/saved providers or a custom URL."""
    names = list(feeds.keys())
    print("\nAvailable RSS providers:")
    for i, name in enumerate(names, start=1):
        print(f"  {i}. {name} ({feeds[name]})")
    custom_option = len(names) + 1
    print(f"  {custom_option}. Enter a custom RSS/Atom URL")

    choice = input("\nSelect a provider number (or paste a URL directly): ").strip()
    if choice.startswith(("http://", "https://")):
        return ("Custom Feed", choice)

    if choice.isdigit():
        idx = int(choice)
        if 1 <= idx <= len(names):
            name = names[idx - 1]
            return (name, feeds[name])
        if idx == custom_option:
            url = input("Feed URL: ").strip()
            name = input("Optional label to save (Enter to skip): ").strip()
            if name and url.startswith(("http://", "https://")):
                save_feed(config_path, name, url)
                print(f"Saved '{name}' to {config_path}")
            return (name or "Custom Feed", url)

    raise ValueError(f"Invalid selection: {choice}")


def resolve_provider(query: str, feeds: dict[str, str]) -> tuple[str, str]:
    """Resolve a CLI argument as a provider name (case-insensitive) or direct URL."""
    if query in feeds:
        return (query, feeds[query])
    lowered = {name.lower(): (name, url) for name, url in feeds.items()}
    if query.lower() in lowered:
        return lowered[query.lower()]
    return ("Custom Feed", query)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch entries from any RSS/Atom feed.")
    parser.add_argument("url", nargs="?", help="Direct RSS/Atom URL or saved provider name")
    parser.add_argument("-n", "--limit", type=int, default=10, help="Number of items to show")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_FEEDS_FILE,
        help="Path to user feeds JSON",
    )
    parser.add_argument("--timeout", type=int, default=15, help="HTTP timeout in seconds")
    args = parser.parse_args()

    feeds = load_feeds(args.config)

    if args.url:
        label, url = resolve_provider(args.url, feeds)
    else:
        try:
            label, url = pick_provider(feeds, args.config)
        except (ValueError, EOFError, KeyboardInterrupt) as exc:
            print(f"\nAborted: {exc}", file=sys.stderr)
            return 1

    if not url.startswith(("http://", "https://")):
        print(f"Invalid URL: {url}", file=sys.stderr)
        return 1

    try:
        parsed = fetch_feed(url, timeout=args.timeout)
    except Exception as exc:
        print(f"Error fetching {url}: {exc}", file=sys.stderr)
        return 1

    feed_title = str(parsed.feed.get("title") or label).strip()
    limit = max(args.limit, 0)
    items = [
        format_entry(entry, i)
        for i, entry in enumerate(parsed.entries[:limit], start=1)
    ]

    if args.json:
        print(
            json.dumps(
                {
                    "provider": label,
                    "feed_title": feed_title,
                    "url": url,
                    "items": items,
                },
                indent=2,
            )
        )
        return 0

    print(f"\n=== {feed_title} ({label}) ===\n")
    for item in items:
        print(f"{item['index']}. {item['title']}")
        print(f"   Published: {item['published']}")
        if item["duration"]:
            print(f"   Duration:  {item['duration']}")
        if item["link"]:
            print(f"   Link:      {item['link']}")
        for enc in item["enclosures"]:
            meta = ", ".join(part for part in (enc["type"], enc["size_readable"]) if part)
            print(f"   Enclosure: {enc['url']} ({meta})")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())