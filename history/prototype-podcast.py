import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import feedparser
import requests

DEFAULT_FEEDS_FILE = Path("feeds.json")

BUILTIN_FEEDS: dict[str, str] = {
    "BBC News": "https://feeds.bbci.co.uk/news/rss.xml",
    "Hacker News": "https://hnrss.org/frontpage",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Python Insider": "https://blog.python.org/feeds/posts/default?alt=rss",
    "NPR Planet Money": "https://feeds.npr.org/510289/podcast.xml",
}

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; PersonalRSSFetcher/1.0)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}


def load_feeds(config_path: Path) -> dict[str, str]:
    """Load saved feeds from JSON, falling back to built-in examples."""
    feeds = dict(BUILTIN_FEEDS)
    if config_path.exists():
        data = json.loads(config_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            feeds.update({str(k): str(v) for k, v in data.items()})
    return feeds


def save_feed(config_path: Path, name: str, url: str) -> None:
    """Persist a custom feed into the JSON config file."""
    current: dict[str, str] = {}
    if config_path.exists():
        current = json.loads(config_path.read_text(encoding="utf-8"))
    current[name] = url
    config_path.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")


def fetch_feed(url: str, timeout: int = 15) -> feedparser.FeedParserDict:
    """Fetch raw XML with requests first so timeouts, TLS, and headers are controllable."""
    response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    if parsed.bozo and not parsed.entries:
        raise RuntimeError(f"Failed to parse feed XML: {parsed.bozo_exception}")
    return parsed


def format_bytes(num_bytes: str | int | None) -> str:
    """Convert enclosure byte length into a readable size string."""
    if not num_bytes:
        return "unknown size"
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        return str(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


def format_entry(entry: Any, index: int) -> dict[str, Any]:
    title = (entry.get("title") or "(no title)").strip()
    link = (entry.get("link") or "").strip()
    published = (
        entry.get("published")
        or entry.get("updated")
        or datetime.now(timezone.utc).isoformat()
    ).strip()
    summary = (entry.get("summary") or "").strip()
    duration = (entry.get("itunes_duration") or "").strip()

    enclosures = [
        {
            "url": enc.get("href", "").strip(),
            "type": enc.get("type", "").strip(),
            "length": enc.get("length"),
            "size_readable": format_bytes(enc.get("length")),
        }
        for enc in (entry.get("enclosures") or [])
        if enc.get("href")
    ]

    return {
        "index": str(index),
        "title": title,
        "published": published,
        "duration": duration,
        "link": link,
        "summary": summary,
        "enclosures": enclosures,
    }


def pick_provider(feeds: dict[str, str]) -> tuple[str, str]:
    """Interactive CLI selector for saved providers or a one-off custom URL."""
    names = list(feeds.keys())
    print("\nAvailable RSS providers:")
    for i, name in enumerate(names, start=1):
        print(f"  {i}. {name} ({feeds[name]})")
    print(f"  {len(names) + 1}. Enter a custom RSS/Atom URL")

    choice = input("\nSelect a provider number (or paste a URL directly): ").strip()
    if choice.startswith(("http://", "https://")):
        return ("Custom Feed", choice)

    if choice.isdigit():
        idx = int(choice)
        if 1 <= idx <= len(names):
            name = names[idx - 1]
            return (name, feeds[name])
        if idx == len(names) + 1:
            url = input("Feed URL: ").strip()
            name = input("Optional label to save (Enter to skip): ").strip()
            if name and url:
                save_feed(DEFAULT_FEEDS_FILE, name, url)
                print(f"Saved '{name}' to {DEFAULT_FEEDS_FILE}")
            return (name or "Custom Feed", url)

    raise ValueError(f"Invalid selection: {choice}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch entries from any RSS/Atom feed.")
    parser.add_argument("url", nargs="?", help="Direct RSS/Atom URL or saved provider name")
    parser.add_argument("-n", "--limit", type=int, default=10, help="Number of items to show")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--config", type=Path, default=DEFAULT_FEEDS_FILE, help="Path to feeds JSON")
    parser.add_argument("--timeout", type=int, default=15, help="HTTP timeout in seconds")
    args = parser.parse_args()

    feeds = load_feeds(args.config)

    if args.url:
        if args.url in feeds:
            label, url = args.url, feeds[args.url]
        else:
            label, url = "Custom Feed", args.url
    else:
        try:
            label, url = pick_provider(feeds)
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

    feed_title = parsed.feed.get("title") or label
    items = [
        format_entry(entry, i)
        for i, entry in enumerate(parsed.entries[: args.limit], start=1)
    ]

    if args.json:
        print(
            json.dumps(
                {"provider": label, "feed_title": feed_title, "url": url, "items": items},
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
            meta = ", ".join(filter(None, [enc["type"], enc["size_readable"]]))
            print(f"   Enclosure: {enc['url']} ({meta})")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())