# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Standalone DOCX search and page preview experiment."""

import base64
import json
import mimetypes
import os
import sys
from pathlib import Path
from threading import Event
from time import perf_counter

from PySide6.QtCore import QByteArray, QFile, QIODevice, QObject, QRectF, QThreadPool, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QPushButton, QScrollArea, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from rgpdf.models import CharacterRef, ExtractedDocument, SearchOptions
from rgpdf.ooxml_worker import ASSET_DIR
from rgpdf.search import SearchInputError, SearchTimedOut, compile_pattern, find_matches
from rgpdf.word_conversion import ConversionCancelled
from rgpdf.word_text import preliminary_document


SCHEME = b"rgpdf-docx"
ROOT = Path(__file__).resolve().parent
PAGE_DPR = 1.5


def extract_pages(pages):
    """Keep page coordinates in CSS pixels, one reference per Python code point."""
    text = []
    refs = []
    for page, runs in enumerate(pages):
        previous = None
        for run in runs:
            paragraph = (run["story"], run["paragraph"])
            bounds = run["bounds"]
            if previous is not None:
                prior_paragraph, prior_y, prior_height = previous
                if paragraph != prior_paragraph or abs(bounds["y"] - prior_y) > prior_height / 2:
                    text.append("\n")
                    refs.append(CharacterRef(page, None))
            previous = (paragraph, bounds["y"], bounds["height"])
            boxes = {}
            for start, end, offset, width in run["clusters"]:
                for index in range(start, end):
                    boxes[index] = (run["x"] + offset, width)
            utf16 = 0
            for char in run["text"]:
                x, width = boxes.get(utf16, (run["x"], run["width"]))
                box = (x, bounds["y"], x + width, bounds["y"] + bounds["height"])
                text.append(char)
                refs.append(CharacterRef(page, None if char.isspace() else box))
                utf16 += 2 if ord(char) > 0xFFFF else 1
        if page + 1 < len(pages):
            text.append("\n")
            refs.append(CharacterRef(page, None))
    return ExtractedDocument("".join(text), tuple(refs), len(pages))


class LocalRequests(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        if info.requestUrl().scheme() != SCHEME.decode():
            info.block(True)


class Assets(QWebEngineUrlSchemeHandler):
    source = None

    def requestStarted(self, job):
        route = job.requestUrl().path()
        if route == "/qwebchannel.js":
            asset = ":/qtwebchannel/qwebchannel.js"
        elif route == "/direct_preview.html":
            asset = str(ROOT / "direct_preview.html")
        elif route == "/input.docx" and self.source is not None:
            asset = str(self.source)
        elif route.startswith("/dist/"):
            dist = (ASSET_DIR / "dist").resolve()
            path = (dist / route.removeprefix("/dist/")).resolve()
            asset = str(path) if dist in path.parents else ""
        else:
            asset = ""
        if not asset or not (device := QFile(asset, job)).open(QIODevice.OpenModeFlag.ReadOnly):
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        mime = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm",
                ".html": "text/html; charset=utf-8"}.get(Path(asset).suffix)
        mime = mime or mimetypes.guess_type(asset)[0] or "application/octet-stream"
        job.reply(QByteArray(mime.encode("ascii")), device)


class Bridge(QObject):
    def __init__(self, view):
        super().__init__(view)
        self.view = view

    @Slot()
    def ready(self):
        self.view.open_button.setEnabled(True)
        self.view.status.setText("請選擇 DOCX")
        if self.view.initial_path:
            self.view.open_path(self.view.initial_path)

    @Slot(str, float, float)
    def indexed(self, data, layout_ms, runs_ms):
        self.view.indexed(data, layout_ms, runs_ms)

    @Slot(int, str)
    def partial(self, revision, data):
        self.view.partial(revision, data)

    @Slot(int, int, str)
    def partialRendered(self, revision, request, image):
        self.view.partial_rendered(revision, request, image)

    @Slot(int, str, float)
    def rendered(self, page, image, elapsed_ms):
        self.view.rendered(page, image, elapsed_ms)

    @Slot(str)
    def failed(self, message):
        self.view.stop_text_search()
        self.view.clear_partial()
        self.view.finish_page()
        self.view.status.setText(message)


class Preview(QWidget):
    text_found = Signal(object, object, object)

    def __init__(self, initial_path=None, pattern=""):
        super().__init__()
        self.initial_path = initial_path
        self.document = None
        self.matches = ()
        self.page = 0
        self.image_page = None
        self.image = QPixmap()
        self.busy = False
        self.text_search = None
        self.early_timing = ""
        self.early_query = None
        self.partial_document = None
        self.partial_match = None
        self.partial_revision = 0
        self.partial_request = 0
        self.partial_visible = False
        self.partial_timing = ""
        self.text_found.connect(self.show_text_results)
        self.setWindowTitle("rgPDF · DOCX 直接搜尋實驗")
        self.resize(1150, 850)
        self.open_button = QPushButton("開啟 DOCX")
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self.choose_file)
        self.pattern = QLineEdit(pattern)
        self.pattern.setPlaceholderText("搜尋文字")
        self.pattern.returnPressed.connect(self.search)
        self.regex = QCheckBox("Regex")
        self.search_button = QPushButton("搜尋")
        self.search_button.clicked.connect(self.search)
        self.previous = QPushButton("上一頁")
        self.previous.clicked.connect(lambda: self.show_page(self.page - 1))
        self.following = QPushButton("下一頁")
        self.following.clicked.connect(lambda: self.show_page(self.page + 1))
        self.page_label = QLabel()
        self.status = QLabel("啟動排版引擎…")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.results = QListWidget()
        self.results.currentRowChanged.connect(self.select_match)
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.canvas)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        splitter = QSplitter()
        splitter.addWidget(self.results)
        splitter.addWidget(self.scroll)
        splitter.setSizes([310, 840])
        toolbar = QHBoxLayout()
        for widget in (self.open_button, self.pattern, self.regex, self.search_button,
                       self.previous, self.following, self.page_label):
            toolbar.addWidget(widget)
        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.status)
        layout.addWidget(splitter, stretch=1)
        self.controls()

        self.assets = Assets(self)
        self.profile = QWebEngineProfile(self)
        self.profile.setUrlRequestInterceptor(LocalRequests(self.profile))
        self.profile.installUrlSchemeHandler(SCHEME, self.assets)
        self.engine = QWebEnginePage(self.profile, self)
        self.channel = QWebChannel(self.engine)
        self.channel.registerObject("preview", Bridge(self))
        self.engine.setWebChannel(self.channel)
        self.engine.loadFinished.connect(self.engine_loaded)
        self.engine.renderProcessTerminated.connect(
            lambda *_: self.status.setText("排版引擎已停止，請重新開啟原型。")
        )
        self.engine.load(QUrl("rgpdf-docx:/direct_preview.html"))

    def engine_loaded(self, ok):
        if not ok:
            self.status.setText("無法載入 DOCX 排版引擎。")

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "開啟 DOCX", filter="Word (*.docx)")
        if path:
            self.open_path(Path(path))

    def open_path(self, path):
        self.stop_text_search()
        self.clear_partial()
        self.early_timing = ""
        self.assets.source = path.resolve()
        self.open_started = perf_counter()
        self.document = None
        self.matches = ()
        self.search_timing = ""
        self.image = QPixmap()
        self.image_page = None
        self.page = 0
        self.canvas.clear()
        self.results.clear()
        self.busy = True
        self.controls()
        self.status.setText(f"正在排版 {path.name}…")
        if self.pattern.text():
            self.search()
        self.engine.runJavaScript("window.openDocx()")

    def closeEvent(self, event):
        self.stop_text_search()
        super().closeEvent(event)

    def stop_text_search(self):
        if self.text_search is not None:
            self.text_search.set()
            self.text_search = None

    def start_text_search(self, options):
        self.stop_text_search()
        self.early_timing = ""
        self.results.clear()
        path = self.assets.source
        self.status.setText(f"正在讀取文字與排版 {path.name}…")
        try:
            compiled = compile_pattern(options)
        except SearchInputError as error:
            self.status.setText(str(error))
            return
        self.search_partial(compiled, options.regex_timeout_seconds)
        request = self.text_search = Event()
        deliver = self.text_found

        def read_text():
            try:
                document = preliminary_document(path, options, request)
            except ConversionCancelled:
                return
            if not request.is_set():
                deliver.emit(request, options, document)

        QThreadPool.globalInstance().start(read_text)

    @Slot(object, object, object)
    def show_text_results(self, request, options, document):
        if request is not self.text_search:
            return
        early_ms = (perf_counter() - self.open_started) * 1000
        self.results.clear()
        if document.matches:
            self.early_query = (options.pattern, options.use_regex)
            self.early_timing = f"首批文字命中 {early_ms:.0f} ms"
            for match in document.matches:
                self.results.addItem(f"初步  {match.context}")
            self.status.setText(f"{len(document.matches)} 筆初步文字命中 · {self.early_timing} · 正在排版…")
        else:
            self.status.setText("正在排版，等待確認搜尋結果…")

    def indexed(self, data, layout_ms, runs_ms):
        self.stop_text_search()
        preview_timing = self.partial_timing
        self.clear_partial()
        self.results.clear()
        start = perf_counter()
        self.document = extract_pages(json.loads(data))
        runs_ms += (perf_counter() - start) * 1000
        total_ms = (perf_counter() - self.open_started) * 1000
        self.timing = f"開啟 {total_ms:.0f} ms（排版 {layout_ms:.0f} · 索引 {runs_ms:.0f} ms）"
        if self.early_timing and self.early_query == (self.pattern.text(), self.regex.isChecked()):
            self.timing = f"{self.early_timing} · {self.timing}"
        if preview_timing:
            self.timing = f"{preview_timing} · {self.timing}"
        self.finish_page()
        self.status.setText(f"{self.assets.source.name} · {self.timing}")
        if self.pattern.text():
            self.search()
        elif self.document.page_count:
            self.show_page(0)

    def search(self):
        if not self.busy and self.document is None:
            return
        start = perf_counter()
        options = SearchOptions(self.assets.source.parent, self.pattern.text(), use_regex=self.regex.isChecked())
        if self.document is None:
            self.clear_partial(keep_index=True)
            self.start_text_search(options)
            return
        if self.busy:
            return
        try:
            matches = find_matches(self.document, compile_pattern(options), options.regex_timeout_seconds)
        except (SearchInputError, SearchTimedOut) as error:
            self.status.setText(str(error))
            return
        self.search_timing = f"{self.timing} · 搜尋 {(perf_counter() - start) * 1000:.0f} ms"
        self.matches = matches
        self.results.clear()
        for match in matches:
            pages = str(match.start_page + 1)
            if match.end_page != match.start_page:
                pages += f"–{match.end_page + 1}"
            self.results.addItem(f"第 {pages} 頁  {match.context}")
        self.status.setText(f"{len(matches)} 筆結果 · {self.search_timing}")
        if matches:
            self.results.setCurrentRow(0)
        elif self.document.page_count:
            self.show_page(self.page)

    def clear_partial(self, *, keep_index=False):
        self.partial_request += 1
        if not keep_index:
            self.partial_document = None
        self.partial_match = None
        self.partial_timing = ""
        if self.partial_visible:
            self.canvas.clear()
            self.page_label.clear()
            self.partial_visible = False

    def partial(self, revision, data):
        if not self.busy or self.document is not None:
            return
        self.partial_revision = revision
        self.partial_document = extract_pages(json.loads(data))
        if self.partial_visible or not self.pattern.text():
            return
        options = SearchOptions(self.assets.source.parent, self.pattern.text(), use_regex=self.regex.isChecked())
        try:
            self.search_partial(compile_pattern(options), options.regex_timeout_seconds)
        except SearchInputError:
            pass

    def search_partial(self, compiled, timeout):
        if self.partial_document is None:
            return
        try:
            matches = find_matches(self.partial_document, compiled, timeout)
        except SearchTimedOut:
            return
        if matches:
            self.partial_match = matches[0]
            self.partial_request += 1
            self.engine.runJavaScript(
                f"window.renderDocxPage({self.partial_match.start_page}, {PAGE_DPR}, "
                f"{self.partial_revision}, {self.partial_request})"
            )

    def partial_rendered(self, revision, request, encoded):
        if (self.document is not None or revision != self.partial_revision
                or request != self.partial_request or self.partial_match is None):
            return
        image = QPixmap()
        if image.loadFromData(base64.b64decode(encoded), "PNG"):
            image.setDevicePixelRatio(PAGE_DPR)
            page = self.partial_match.start_page
            self.paint_image(image, self.partial_match, page)
            self.partial_visible = True
            elapsed = (perf_counter() - self.open_started) * 1000
            self.partial_timing = f"暫定預覽 {elapsed:.0f} ms"
            self.page_label.setText(f"暫定第 {page + 1} 頁 · 排版中")

    def select_match(self, row):
        if 0 <= row < len(self.matches):
            self.show_page(self.matches[row].start_page)

    def show_page(self, page):
        if self.busy or self.document is None or not 0 <= page < self.document.page_count:
            return
        self.page = page
        if self.image_page == page:
            self.paint_page()
            self.controls()
            return
        self.busy = True
        self.controls()
        self.engine.runJavaScript(f"window.renderDocxPage({page}, {PAGE_DPR})")

    def rendered(self, page, image, elapsed_ms):
        self.image = QPixmap()
        if self.image.loadFromData(base64.b64decode(image), "PNG"):
            self.image.setDevicePixelRatio(PAGE_DPR)
            self.image_page = page
            self.paint_page()
            self.status.setText(f"{len(self.matches)} 筆結果 · "
                                f"{self.search_timing or self.timing} · 繪製 {elapsed_ms:.0f} ms")
        else:
            self.image_page = None
            self.status.setText("無法讀取頁面圖片。")
        self.finish_page()

    def paint_page(self):
        row = self.results.currentRow()
        match = self.matches[row] if 0 <= row < len(self.matches) else None
        self.paint_image(self.image, match, self.page)

    def paint_image(self, image, match, page):
        pixmap = image.copy()
        first = None
        if match is not None:
            with QPainter(pixmap) as painter:
                for highlight in match.highlights:
                    if highlight.page_index == page:
                        for x0, y0, x1, y1 in highlight.rectangles:
                            if first is None:
                                first = (int(x0), int(y0))
                            painter.fillRect(QRectF(x0, y0, x1 - x0, y1 - y0), QColor(255, 220, 0, 90))
        self.canvas.setPixmap(pixmap)
        self.canvas.resize(pixmap.deviceIndependentSize().toSize())
        if first:
            self.scroll.ensureVisible(*first, 40, 40)
        else:
            self.scroll.verticalScrollBar().setValue(0)

    def finish_page(self):
        self.busy = False
        self.open_button.setEnabled(True)
        self.controls()

    def controls(self):
        if self.busy:
            self.open_button.setEnabled(False)
        count = self.document.page_count if self.document else 0
        laying_out = self.busy and self.document is None
        self.search_button.setEnabled(laying_out or (not self.busy and count > 0))
        self.results.setEnabled(laying_out or not self.busy)
        self.previous.setEnabled(not self.busy and self.page > 0)
        self.following.setEnabled(not self.busy and self.page + 1 < count)
        if not self.partial_visible:
            self.page_label.setText(f"{self.page + 1} / {count}" if count else "")


def register_scheme():
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Path)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.FetchApiAllowed)
    QWebEngineUrlScheme.registerScheme(scheme)


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?")
    parser.add_argument("pattern", nargs="?", default="")
    args = parser.parse_args()
    if args.path and (args.path.suffix.lower() != ".docx" or not args.path.is_file()):
        parser.error("Please specify an existing .docx file.")
    # The Qt widget shows page images, so its WebEngine page is always hidden.
    # Keep Chromium from throttling DOCX layout and page rendering in this process.
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    for option in ("--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                   "--disable-backgrounding-occluded-windows"):
        if option not in flags.split():
            flags = f"{flags} {option}".strip()
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = flags
    register_scheme()
    app = QApplication([sys.argv[0]])
    view = Preview(args.path, args.pattern)
    view.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
