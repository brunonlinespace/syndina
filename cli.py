"""Headless counterpart of the supplied prototype's fetch command."""
import argparse
import json
import sys
from pathlib import Path
from .product import PRODUCT
from .provider_store import load_personal, merged_providers, resolve_provider
from .feed_engine import fetch_feed


def main(argv=None):
    parser = argparse.ArgumentParser(prog='Felina Fetcher --syndina-fetch')
    parser.add_argument('url', help='HTTP(S) feed URL or provider name')
    parser.add_argument('-n', '--limit', type=int, default=100)
    parser.add_argument('--timeout', type=int, default=15)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--config', type=Path, default=PRODUCT.config_directory() / 'syndina-feeds.json')
    args = parser.parse_args(argv)
    try:
        label, url = resolve_provider(args.url, merged_providers(load_personal(args.config)))
        feed = fetch_feed(url, label, limit=args.limit, timeout=args.timeout)
    except KeyboardInterrupt:
        print('Cancelled.', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'Fetch failed: {exc}', file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(feed.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(feed.feed_title)
        for item in feed.items:
            print(f'{item.index}. {item.title}')
            if item.published: print('   Published:', item.published)
            if item.duration: print('   Duration:', item.duration)
            if item.link: print('   Link:', item.link)
            for enc in item.enclosures:
                print(f'   Enclosure: {enc.url} ({enc.size_readable})')
        for warning in feed.warnings:
            print('Warning:', warning, file=sys.stderr)
    return 0
