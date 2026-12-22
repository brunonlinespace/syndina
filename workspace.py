"""Syndina operations: shared Felina workspace, original worker and provider dialog."""
from pathlib import Path
from threading import Event
from time import monotonic
import csv
import io
import json
import os

from PyQt6.QtCore import Qt, QSettings, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QActionGroup, QDesktopServices
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QComboBox,
    QCompleter, QPushButton, QSpinBox, QSplitter, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QPlainTextEdit, QProgressBar, QFileDialog, QMessageBox,
    QDialog, QDialogButtonBox, QListWidget, QScrollArea, QAbstractItemView,
    QSizePolicy,
)
from .product import PRODUCT
from . import feed_engine
from .feed_engine import FetchError, Cancelled, format_bytes, validate_url
from .enclosure_downloader import download_enclosure
from .provider_catalogue import STARTER_FEEDS
from .provider_store import load_personal, merged_providers, save_personal, validate_name, atomic_write

ROLE = Qt.ItemDataRole.UserRole


class Worker(QThread):
    # Object signals avoid signed Qt-int overflow for 2 GiB transfers.
    result = pyqtSignal(object)
    progress = pyqtSignal(object)
    problem = pyqtSignal(str)
    outcome = pyqtSignal(str)

    def __init__(self, task, payload, timeout, parent=None):
        super().__init__(parent)
        self.task, self.payload, self.timeout = task, payload, timeout
        self.cancel = Event()
        self.last_progress = 0.0

    def stop(self):
        self.cancel.set()

    def report_progress(self, label, done, total):
        now = monotonic()
        if now - self.last_progress >= 0.1 or (total and done == total):
            self.last_progress = now
            self.progress.emit((label, done, total))

    def run(self):
        failures = 0
        try:
            if self.task == 'fetch':
                label, url, limit = self.payload
                result = feed_engine.fetch_feed(
                    url, label, limit=limit, timeout=self.timeout, cancel=self.cancel,
                    progress=lambda done,total: self.report_progress('Fetching feed', done, total))
                self.cancelled_check()
                self.result.emit(('feed', result))
            else:
                urls, folder = self.payload
                for i, url in enumerate(urls, 1):
                    self.cancelled_check()
                    try:
                        downloaded = download_enclosure(
                            url, folder, timeout=self.timeout, cancel=self.cancel,
                            progress=lambda done,total: self.report_progress(f'Downloading {i}/{len(urls)}', done, total))
                        self.result.emit(('download', downloaded))
                    except Cancelled:
                        raise
                    except Exception as exc:
                        failures += 1
                        self.problem.emit(f'{url}: {exc}')
            self.outcome.emit('Completed with errors' if failures else 'Completed')
        except Cancelled:
            self.outcome.emit('Cancelled')
        except Exception as exc:
            self.problem.emit(str(exc))
            self.outcome.emit('Failed')

    def cancelled_check(self):
        feed_engine.check_cancel(self.cancel)


class ProviderDialog(QDialog):
    """Edit personal entries in a transaction; starter catalogue stays immutable."""
    def __init__(self, parent, path):
        super().__init__(parent)
        self.setWindowTitle('Manage Providers')
        self.resize(620, 410)
        self.path = Path(path)
        self.original = load_personal(self.path)
        self.values = dict(self.original)
        self.selected = None
        layout = QVBoxLayout(self)
        info = QLabel(f'{len(STARTER_FEEDS)} supplied providers are available from the main selector. Personal providers may override a supplied name.')
        info.setWordWrap(True)
        layout.addWidget(info)
        self.list = QListWidget()
        layout.addWidget(self.list, 1)
        form = QFormLayout()
        self.name = QLineEdit()
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://example.org/feed.xml')
        form.addRow('Name:', self.name)
        form.addRow('Feed URL:', self.url)
        layout.addLayout(form)
        row = QHBoxLayout()
        for label, slot in (('New', self.new), ('Apply Entry', self.apply_entry), ('Remove', self.remove)):
            button = QPushButton(label)
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.list.currentTextChanged.connect(self.select)
        self.refresh()

    def refresh(self, name=None):
        self.list.blockSignals(True)
        self.list.clear()
        for key in sorted(self.values, key=str.casefold):
            self.list.addItem(key)
        if name:
            matches = self.list.findItems(name, Qt.MatchFlag.MatchExactly)
            if matches:
                self.list.setCurrentItem(matches[0])
        self.list.blockSignals(False)

    def select(self, key):
        self.selected = key if key in self.values else None
        self.name.setText(key if self.selected else '')
        self.url.setText(self.values.get(key, ''))

    def new(self):
        self.list.clearSelection()
        self.list.setCurrentRow(-1)
        self.select('')
        self.name.setFocus()

    def apply_entry(self):
        try:
            name = validate_name(self.name.text())
            url = validate_url(self.url.text())
            if any(k.casefold() == name.casefold() and k != self.selected for k in self.values):
                raise FetchError('A personal provider with that name already exists.')
            if self.selected is not None:
                self.values.pop(self.selected, None)
            self.values[name] = url
            self.selected = name
            self.refresh(name)
            return True
        except FetchError as exc:
            QMessageBox.warning(self, 'Provider', str(exc))
            return False

    def remove(self):
        if self.selected is not None:
            self.values.pop(self.selected, None)
            self.new()
            self.refresh()

    def save(self):
        # Commit pending form edits as well as changes already applied.
        name, url = self.name.text().strip(), self.url.text().strip()
        if (name or url) and (self.selected != name or self.values.get(name) != url):
            if not self.apply_entry():
                return
        try:
            self.values = save_personal(self.path, self.values, expected=self.original)
        except (OSError, FetchError) as exc:
            QMessageBox.warning(self, 'Provider', str(exc))
            return
        self.accept()


class SyndinaController:
    """Bind existing feed operations to host-created controls."""
    def initialize_controller(self, host):
        self.host = host
        self.worker = None
        self.feed = None
        self.downloads = []
        self.errors = []
        self._closing = False
        self._outcome = 'Ready'
        self.config_directory = Path(host.engine_config_directory)
        self.config_directory.mkdir(parents=True, exist_ok=True)
        self.settings = QSettings(str(self.config_directory / (PRODUCT.config_id + '.conf')), QSettings.Format.IniFormat)
        self.providers_path = self.config_directory / 'syndina-feeds.json'
        self.personal = {}
        self.provider_warning = ''

    def restore_operational_settings(self):
        for widget, key, default in ((self.limit, 'limit', 100), (self.timeout, 'timeout', 15)):
            try:
                widget.setValue(self.settings.value(key, default, type=int))
            except (TypeError, ValueError):
                widget.setValue(default)
        self.folder.setText(self.settings.value('folder', str(Path.home() / 'Downloads' / 'Felina Fetcher'), type=str))
        self.refresh_providers(self.settings.value('feed_url', '', type=str))
        self.update_controls()
        if self.provider_warning:
            self.record_error(self.provider_warning)

    def save_operational_settings(self):
        values = {'feed_url':self.url_edit.text(), 'limit':self.limit.value(), 'timeout':self.timeout.value(),
                  'folder':self.folder.text()}
        for key, value in values.items():
            self.settings.setValue(key, value)
        self.settings.sync()

    def refresh_providers(self, keep_url=''):
        self.provider_warning = ''
        try:
            self.personal = load_personal(self.providers_path)
        except FetchError as exc:
            self.personal = {}
            self.provider_warning = str(exc)
        self.providers = merged_providers(self.personal)
        self.provider.blockSignals(True)
        self.provider.clear()
        self.provider.addItem('Custom Feed', '')
        for name, url in self.providers.items():
            self.provider.addItem(name, url)
        index = self.provider.findData(keep_url) if keep_url else 0
        self.provider.setCurrentIndex(max(index, 0))
        self.provider.blockSignals(False)
        self.url_edit.setText(keep_url)


    def provider_selected(self, index):
        url = self.provider.itemData(index)
        if url:
            self.url_edit.setText(url)
        else:
            self.url_edit.clear()
            self.url_edit.setFocus()


    def provider_typed(self):
        name = self.provider.currentText().strip().casefold()
        for key, url in self.providers.items():
            if key.casefold() == name:
                self.provider.setCurrentIndex(self.provider.findData(url))
                self.url_edit.setText(url)
                return


    def manage_providers(self):
        if self.worker or self._closing:
            return
        try:
            dialog = ProviderDialog(self, self.providers_path)
        except FetchError as exc:
            QMessageBox.warning(self, 'Manage Providers', str(exc))
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.refresh_providers(self.url_edit.text())
        dialog.deleteLater()


    def choose_folder(self):
        value = QFileDialog.getExistingDirectory(self, 'Choose Downloads Folder', self.folder.text())
        if value:
            self.folder.setText(value)
            self._save_settings()


    def open_folder(self):
        try:
            if not self.folder.text().strip():
                raise ValueError('Choose a download folder first.')
            folder = Path(self.folder.text()).expanduser().resolve()
            folder.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Download folder', str(exc))


    def start_fetch(self):
        if self.worker or self._closing:
            return
        try:
            url = validate_url(self.url_edit.text())
        except FetchError as exc:
            QMessageBox.warning(self, 'Feed URL', str(exc))
            return
        label = next((name for name, value in self.providers.items() if value == url), 'Custom Feed')
        self.log(f'Fetching {label}: {url}')
        self.start_worker('fetch', (label, url, self.limit.value()))


    def selected_enclosures(self):
        if self.log_tabs.currentWidget() is self.review_pages['enclosures']:
            return tuple(dict.fromkeys(item.data(0, ROLE) for item in self.enclosures.selectedItems() if not item.isHidden()))
        if self.log_tabs.currentWidget() is self.review_pages['entries']:
            return tuple(dict.fromkeys(enc.url for item in self.entries.selectedItems() if not item.isHidden()
                                       for enc in item.data(0, ROLE).enclosures))
        return ()


    def start_download(self):
        if self.worker or self._closing:
            return
        urls = self.selected_enclosures()
        if not urls:
            return
        folder = self.folder.text().strip()
        if not folder:
            QMessageBox.warning(self, 'Download folder', 'Choose a download folder first.')
            return
        self.log(f'Downloading {len(urls)} selected enclosure(s).')
        self.start_worker('download', (urls, folder))


    def start_worker(self, task, payload):
        self._outcome = 'Working'
        self.worker = Worker(task, payload, self.timeout.value(), self)
        self.worker.result.connect(self.worker_result)
        self.worker.progress.connect(self.worker_progress)
        self.worker.problem.connect(self.record_error)
        self.worker.outcome.connect(self.worker_outcome)
        self.worker.finished.connect(self.worker_finished)
        self.status_message.setText('Fetching feed…' if task == 'fetch' else 'Downloading…')
        self.busy_bar.setRange(0, 0)
        self._save_settings()
        self.update_controls()
        self.worker.start()


    def stop(self):
        if self.worker:
            self.worker.stop()
            self.status_message.setText('Stopping…')
            self.update_controls()


    def worker_result(self, payload):
        kind, result = payload
        if kind == 'feed':
            self.feed = result
            self.populate_entries()
            self.log(f'Fetched {len(result.items)} of {result.total_entries} entries.')
            for warning in result.warnings:
                self.record_error('Feed warning: ' + warning)
        else:
            self.downloads.append(result)
            item = QTreeWidgetItem([result.path, format_bytes(result.size), result.url])
            item.setData(0, ROLE, result.path)
            self.download_table.addTopLevelItem(item)
            self.log('Downloaded ' + result.path)
            self.update_counts()
            self.filter_rows()


    def worker_progress(self, value):
        label, received, expected = value
        self.status_message.setText(f'{label} — {format_bytes(received)}' + (f' / {format_bytes(expected)}' if expected else ''))
        if expected and expected > 0:
            self.busy_bar.setRange(0, 1000)
            self.busy_bar.setValue(min(1000, int(received * 1000 / expected)))
        else:
            self.busy_bar.setRange(0, 0)


    def worker_outcome(self, state):
        self._outcome = state


    def worker_finished(self):
        worker, self.worker = self.worker, None
        if worker:
            worker.deleteLater()
        self._set_progress_idle()
        self.status_message.setText(self._outcome)
        self.log(self._outcome)
        self.update_controls()


    def populate_entries(self):
        self.entries.setUpdatesEnabled(False)
        self.enclosures.setUpdatesEnabled(False)
        self.entries.blockSignals(True)
        self.enclosures.blockSignals(True)
        self.entries.setSortingEnabled(False)
        self.enclosures.setSortingEnabled(False)
        try:
            self.entries.clear()
            self.enclosures.clear()
            self.summary.clear()
            for entry in self.feed.items:
                row = QTreeWidgetItem([entry.title, entry.published, entry.duration, str(len(entry.enclosures)), entry.link])
                row.setData(0, ROLE, entry)
                self.entries.addTopLevelItem(row)
                for enc in entry.enclosures:
                    item = QTreeWidgetItem([entry.title, enc.type or 'Unknown', enc.size_readable, enc.url])
                    item.setData(0, ROLE, enc.url)
                    self.enclosures.addTopLevelItem(item)
        finally:
            self.entries.setSortingEnabled(True)
            self.enclosures.setSortingEnabled(True)
            self.entries.blockSignals(False)
            self.enclosures.blockSignals(False)
            self.entries.setUpdatesEnabled(True)
            self.enclosures.setUpdatesEnabled(True)
        self.feed_heading.setText(f'{self.feed.feed_title} — {len(self.feed.items)} / {self.feed.total_entries} entries')
        self.log_tabs.setCurrentWidget(self.review_pages['entries'])
        self.filter_rows()
        self.update_counts()
        self.update_controls()


    def entry_details(self):
        selected = self.entries.selectedItems()
        if not selected:
            self.summary.clear()
            return
        entry = selected[0].data(0, ROLE)
        if entry:
            self.summary.setPlainText('\n'.join((entry.title, entry.published or 'Publication date unknown',
                                               entry.link, '', entry.summary)))


    def open_entry(self, item, column=0):
        entry = item.data(0, ROLE)
        if entry and entry.link:
            QDesktopServices.openUrl(QUrl(validate_url(entry.link)))


    def open_selected_entry(self):
        selected = self.entries.selectedItems()
        if selected and not selected[0].isHidden():
            self.open_entry(selected[0])


    def open_download(self, item, column=0):
        path = item.data(0, ROLE)
        if path:
            # Open the containing folder, never execute an enclosure.
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))


    def filter_rows(self, *_):
        needle = self.search.text().casefold()
        for tree in (self.entries, self.enclosures, self.download_table):
            for index in range(tree.topLevelItemCount()):
                item = tree.topLevelItem(index)
                hidden = bool(needle) and not any(needle in item.text(c).casefold() for c in range(tree.columnCount()))
                if hidden and item.isSelected():
                    item.setSelected(False)
                item.setHidden(hidden)
        self.update_controls()


    def focus_filter(self):
        self.show_review_action.setChecked(True)
        self.toggle_review()
        self.search.setFocus()
        self.search.selectAll()


    def update_counts(self):
        self.download_count.setText(f'Downloaded Files: {len(self.downloads)}')
        self.error_count.setText(f'Errors: {len(self.errors)}')
        self.log_tabs.setTabText(self._review_index('entries'), f'Entries ({self.entries.topLevelItemCount()})')
        self.log_tabs.setTabText(self._review_index('enclosures'), f'Enclosures ({self.enclosures.topLevelItemCount()})')
        self.log_tabs.setTabText(self._review_index('downloads'), f'Downloads ({len(self.downloads)})')
        self.log_tabs.setTabText(self._review_index('errors'), f'Errors ({len(self.errors)})')


    def log(self, value):
        self.activity_log.appendPlainText(str(value))


    def record_error(self, value):
        self.errors.append(str(value))
        self.error_log.appendPlainText(str(value))
        self.update_counts()


    def export_feed(self, kind):
        if self.feed is None:
            return
        suffix = '.' + kind
        default = str(Path(self.folder.text() or str(Path.home())) / ('felina-feed' + suffix))
        path, _ = QFileDialog.getSaveFileName(self, 'Export Feed', default, f'{kind.upper()} (*{suffix})')
        if not path:
            return
        path = Path(path)
        if not path.suffix:
            path = path.with_suffix(suffix)
            if path.exists() and QMessageBox.question(self, 'Overwrite export?', f'Replace {path}?') != QMessageBox.StandardButton.Yes:
                return
        try:
            if kind == 'xml':
                payload = self.feed.raw
            elif kind == 'json':
                payload = (json.dumps(self.feed.to_dict(), ensure_ascii=False, indent=2) + '\n').encode('utf-8')
            else:
                stream = io.StringIO(newline='')
                writer = csv.writer(stream)
                writer.writerow(('Title','Published','Published UTC','Duration','Link','Summary','Enclosures'))
                # Spreadsheet formula injection: prefix potentially executable cells.
                def cell(value):
                    value = str(value)
                    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t','\r','\n')) else value
                for item in self.feed.items:
                    writer.writerow(cell(value) for value in (item.title,item.published,item.published_utc,
                                     item.duration,item.link,item.summary,'\n'.join(x.url for x in item.enclosures)))
                payload = stream.getvalue().encode('utf-8-sig')
            atomic_write(path, payload)
            self.log('Saved ' + str(path))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Export Feed', str(exc))


    def update_controls(self, *_):
        if not hasattr(self, 'fetch_action'):
            return
        running = self.worker is not None
        ready = not running and not self._closing
        has_url = bool(self.url_edit.text().strip())
        self.fetch_action.setEnabled(ready and has_url)
        download = ready and bool(self.selected_enclosures())
        self.download_action.setEnabled(download)
        stopping = running and not self.worker.cancel.is_set()
        self.stop_action.setEnabled(stopping)
        self._sync_primary_toggle_button(running)
        self.manage_action.setEnabled(ready)
        for a in (self.export_json, self.export_csv, self.export_xml):
            a.setEnabled(self.feed is not None and not self._closing)


    def discard_failed_initialization(self):
        self.stop_initialization_timers()


    def operation_active(self):
        return self.worker is not None


    def begin_shutdown(self):
        self._closing = True
        self.dismiss_engine_notifications()
        self._save_settings()
        self.stop()


    def shutdown_ready(self):
        return self.worker is None


    def finalize_shutdown(self):
        pass


    def finish_after_event_loop(self):
        self.wait_for_completion_signal(self.worker)


