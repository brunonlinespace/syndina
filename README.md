<p align="center">
  <a href="https://github.com/brunonlinespace/syndina">
    <img src="assets/branding/syndina.png" alt="Syndina" width="256">
  </a>
</p>

# Syndina

**Friendly. Fast. Focused.**

Syndina is a focused RSS, Atom and podcast feed retrieval engine built with Python, PyQt6, Requests and Feedparser for Felina Fetcher. It combines feed inspection, inert entry previews, original feed exports and selected enclosure downloads.

Current release: **0.0.7**

Repository: <https://github.com/brunonlinespace/syndina>

## What Syndina is

Syndina is for people who want to fetch and review syndicated content without a browser-style feed reader or continuously running service. Enter a feed URL or choose a supplied or personal provider, fetch its entries, inspect metadata and transfer selected publisher-provided enclosures.

Feed fetching is distinct from downloading files. Selecting a provider does not start a fetch; the feed is kept in memory until exported.

## Highlights

- RSS and Atom retrieval with podcast metadata and enclosure links.
- 44 supplied provider URLs and editable personal provider records.
- Configurable entry limit and HTTP timeout.
- Five movable Review tabs with resizable read-only plain-text entry preview.
- Multi-selection of entries and enclosures; explicit Download Selected.
- Original XML, JSON and CSV exports; no native-file transcoding.
- Temporary-file publication and no overwrite of completed files.
- Four Configuration layouts, search and independent visibility controls.
- Shared documentation, About and searchable Keyboard Shortcuts.

## Interface

**File · View · Fetch · Engines · Help**

SOURCE holds the feed URL and provider selection; CONFIGURATION holds the entry limit, timeout and destination; REVIEW presents entries and downloads; PROGRESS holds fetch/stop and selected-download controls.

### File

Choose or open the download folder, export the feed as JSON, CSV or original XML, and exit Felina.

### View

Engine Selector, Configuration, Review, Status Bar, Default Review, Layout and Filter Results.

### Fetch

Fetch Feed, Download Selected, Stop, Manage Providers… and Open Selected Entry.

### Help

Help begins with the shared searchable Keyboard Shortcuts dialog, followed by a Felina Fetcher group (documentation, GitHub repository, issue tracker and About) and a separate active engine group with the same four entries. Any engine-specific Help commands appear below a separator.

## Source and provider management

Choose a provider or enter/paste an HTTP(S) feed URL. Press F5 or Fetch Feed. The supplied URLs are starter examples, not a guarantee of live availability. In Manage Providers, add or edit personal entries and save. A personal name may override a supplied name case-insensitively. Corrupt saved JSON is reported and preserved; starters remain available.

## Configuration

- **Entry limit:** default 100, maximum 10,000; 0 retains metadata only.
- **HTTP timeout:** default 15 seconds, selectable 1–120 seconds.
- **Download folder:** defaults to `~/Downloads/Felina Fetcher/`.
- **Export Feed:** save original feed bytes, JSON or CSV.

## Review and preview

| Tab | Contents |
| --- | --- |
| Entries | Title, published date, duration, enclosure count and link; resizable inert preview of the selected entry. |
| Enclosures | Entry, type, declared size and source URL. |
| Downloads | File, size and source URL; double-click opens its containing folder. |
| Errors | Feed and transfer problems. |
| Activity | Chronological operational events. |

Filter entries, enclosures or downloads. The preview is inert plain text, not rendered publisher HTML. Missing dates remain missing. No article pages or embedded images are fetched automatically.

## Downloads and export

Select one or more entries to transfer their enclosures, or select specific enclosure rows. Download Selected retrieves publisher-provided bytes without transcoding. Completed files are published through temporary files; partial output is normally removed on error or cancellation. Existing completed files are not overwritten.

Save Original Feed XML stores the received entity bytes. JSON preserves parsed metadata and CSV prefixes formula-like cells with an apostrophe. Exports are independent of subsequent fetches.

## Errors, limits and access

HTTPS certificates are verified; downgrades are refused. Feed bodies are limited to 16 MiB, enclosures to 2 GiB per file and redirects to eight. External XML entity declarations are rejected. Malformed but recoverable feeds report warnings. Stop is cooperative and may wait for a current read, connection or DNS lookup.

Ambient netrc credentials and environment proxy settings are not used; there is no authentication/proxy configuration. No automatic fetching, feed discovery, cloud sync or background monitoring occurs. Treat publisher-supplied files as untrusted and respect access rights.

## Drag and drop

Use the provider selector, typing or paste for feed URLs. Dedicated validated URL drag-and-drop across the active Syndina workspace is not declared. Review tabs can be reordered by dragging; that does not start retrieval.

## Layouts

**View → Engine Selector** places the selector at the top, left or right sidebar, with independent Show Labels and Show Logos controls. At least one representation remains visible.

**View → Layout** provides four persistent Configuration placements:

- **Configuration — Top** (`Ctrl+1`)
- **Configuration — Right Sidebar** (`Ctrl+2`)
- **Configuration — Bottom** (`Ctrl+3`)
- **Configuration — Left Sidebar** (`Ctrl+4`)

Top and Bottom use compact control rows. The sidebars group controls vertically and can be resized. Configuration, Review and Status Bar can be shown or hidden independently. Review tabs can be reordered, and **View → Default Review** selects the default tab. Felina owns the common visual settings; operational settings remain independent.

## Useful keyboard shortcuts

| Command | Shortcut |
| --- | --- |
| Open Download Folder | `Ctrl+O` |
| Choose Download Folder… | `Ctrl+Shift+O` |
| Fetch Feed | `F5` |
| Stop | `Shift+F5 / Esc` |
| Filter Results | `Ctrl+F` |
| Start from source field | `Enter / Return` |
| Engine Manager… | `Ctrl+Shift+E` |
| Install Engine… | `Ctrl+Shift+I` |
| Previous Engine | `Ctrl+Left / Ctrl+Up` |
| Next Engine | `Ctrl+Right / Ctrl+Down` |
| Configuration | `Ctrl+Alt+C` |
| Review | `Ctrl+Alt+R` |
| Status Bar | `Ctrl+Alt+S` |
| Configuration — Top | `Ctrl+1` |
| Configuration — Right Sidebar | `Ctrl+2` |
| Configuration — Bottom | `Ctrl+3` |
| Configuration — Left Sidebar | `Ctrl+4` |
| Engine Documentation | `F1` |
| Felina Fetcher Documentation | `Shift+F1` |
| Keyboard Shortcuts | `Ctrl+Shift+/` |
| Exit | `Ctrl+Q` |

The searchable **Help → Keyboard Shortcuts** dialog is the authoritative reference for current commands. Ctrl+Arrow navigation is reserved in the main window, including editable text fields.

## Running from source and installation

Syndina is an independently released **API 3 engine for [Felina Fetcher](https://github.com/brunonlinespace/felina-fetcher)**, not a standalone application or individual Suite Pythoine component. The corresponding workbench release is Felina Fetcher 0.2.8.

Install Felina from its own source or native build, or as a single Extension through a compatible [Suite Pythoine](https://github.com/pythoine/suite/) catalogue. Engines are installed within Felina.

From the extracted Felina source root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r felina_fetcher/requirements.txt
python main.py
```

On Windows use `.venv\Scripts\python.exe` instead of the activated interpreter. For an additional engine dependency, install `python -m pip install -r /path/to/syndina/requirements.txt` in the *same* Python environment. Frozen hosts must contain the Python runtime dependencies at build time.

Download the published [Syndina engine ZIP](https://github.com/brunonlinespace/syndina/releases), not GitHub's generated source archive. In Felina use **Engines → Install Engine…** (`Ctrl+Shift+I`), then restart. Alternatively extract the single `syndina/` directory into one of these locations while every Felina instance is closed:

| Mode | Engine directory |
| --- | --- |
| Linux user | `$XDG_DATA_HOME/brunonlinespace/felina-fetcher/engines/` (default `~/.local/share/brunonlinespace/felina-fetcher/engines/`) |
| Windows user | `%LOCALAPPDATA%\brunonlinespace\felina-fetcher\engines\` |
| Source portable | `felina_fetcher/engines/` under the Felina source root |
| Frozen portable | `engines/` beside the executable or outer AppImage |

Engines opens both stores. User packages take precedence; update by closing all instances and replacing the directory (do not merge files). Only install trusted code. Engine Manager (`Ctrl+Shift+E`) reports engine identity and availability. Host version probe: `python3 -S main.py --version`. The actual engine version appears in the title bar and About dialog. No automatic dependency installation or preference migration.

Syndina requires Requests and Feedparser. It does not need a JavaScript runtime, FFmpeg or external downloader. From the Felina source root:

```bash
python main.py --syndina-fetch "https://example.org/feed.xml" --limit 100 --json
```

Replace the example with a valid public feed URL or provider name; `--timeout` and `--config` are optional.

## Validation

From the extracted `syndina/` package directory:

```bash
sha256sum --check ENGINE_MANIFEST.sha256
```

The manifest covers every package file except itself. Felina validates API 3 metadata and integrity before loading. With the engine installed, from the host source root:

```bash
python main.py --felina-host-smoke-test
```

The retained host QA exercises feed operations, provider state, shared UI, preview and selections. See [Feed guide](docs/FEED_GUIDE.md) and [Installation guide](docs/INSTALL_ENGINE.md).

The host smoke probe tests local startup and workspace construction, not public-provider availability. See release validation for native Qt, frozen-runtime and live-operation limitations. Processing code remains unchanged from the preceding engine release.

## Preferences and diagnostics

Syndina stores its operational preferences separately in the Felina Fetcher configuration directory. Default Linux path:

```text
~/.config/brunonlinespace/felina-fetcher/engines/syndina.conf
```

The XDG configuration location is respected; Windows uses `%APPDATA%\brunonlinespace\felina-fetcher\engines\syndina.conf`. About shows the actual configuration file.

Preferences include feed URL, entry limit, timeout and folder. Personal providers are stored in `syndina-feeds.json` in the same directory.

Felina owns window geometry, selector options, visual layout, visibility and per-engine review order/default. Unhandled failures are logged by Felina where possible. No standalone preference migration is performed.

## Scope

Syndina retrieves known feeds, metadata and selected enclosures; it is not a browser, automatic feed discovery service, synchronising aggregator or general-purpose media downloader.

## License

Syndina is licensed under the **GNU General Public License v3.0 or later**. See [LICENSE](LICENSE) for the complete license text.

## Links

- Syndina: <https://github.com/brunonlinespace/syndina>
- Felina Fetcher: <https://github.com/brunonlinespace/felina-fetcher>
- Issues: <https://github.com/brunonlinespace/syndina/issues>
- Suite Pythoine: <https://github.com/pythoine/suite>
- Publisher: <https://github.com/brunonlinespace/>

Copyright © 2026 Bruno Machado.
