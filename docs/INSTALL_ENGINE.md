# Syndina

Current release: 0.0.6

RSS, Atom and podcast metadata and selected enclosures.
Processing foundation: 0.0.1.

This is an engine for Felina Fetcher 0.2.4 or a compatible newer host (Lindo API 3), not a standalone application. Use **Engines → Install Engine…** with the released engine ZIP, or extract the contained syndina/ directory into a supported engines folder while the host is closed. Restart Felina Fetcher. The host ships its shared Python runtime dependencies; for source use, install the host requirements. No automatic dependency installation.

The engine now uses Felina’s shared SOURCE, CONFIGURATION, REVIEW and PROGRESS workspace. Provider management, five movable review tabs, inert resizable entry preview, multi-selection, selected enclosure transfers and original XML/JSON/CSV exports remain available. F5 fetches, Shift+F5 or Esc stops, Ctrl+F filters. Existing feed URL, entry limit, timeout, folder and personal providers are retained in the same engine configuration. No processing or dependency changes.

Repository: https://github.com/pythoine/syndina
Publisher: brunonlinespace
License: GNU GPL v3 or later.

See [Feed guide](docs/FEED_GUIDE.md). The headless command is python main.py --syndina-fetch URL.
