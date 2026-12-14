# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

import math
from pathlib import Path
import sys
from threading import Event

import pymupdf as fitz
from PySide6.QtCore import QByteArray, QBuffer, QEvent, QIODevice, QMimeData, QObject, QRectF, QRunnable, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QStackedWidget,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from rgpdf.buttons import SettingsButton
from rgpdf.busy_indicator import BusyIndicator
from rgpdf.i18n import translate
from rgpdf.models import TextMatch
from rgpdf.pdf_passwords import PdfPasswords
from rgpdf.preview_text import PageText, SelectablePageLabel, extract_page_text, merge_page_texts, page_text_from_layout
from rgpdf.word_conversion import ConversionCancelled, WordConversionError


class PreviewRenderSignals(QObject):
    finished = Signal(int, object, int, float, object)
    cached = Signal(int, object, int, float, object)
    failed = Signal(int)


LAYOUT_MODES = ("single", "spread", "cover")


def spread_start(index: int, mode: str) -> int:
    """First page of the spread containing ``index``."""
    if mode == "spread":
        return index - index % 2
    if mode == "cover":
        return 0 if index == 0 else index - (index - 1) % 2
    return index


def spread_slots(index: int, page_count: int, mode: str) -> list[tuple[int, int]]:
    """Visible (page, slot) pairs; slot 0 is the left half, 1 the right half."""
    start = spread_start(index, mode)
    if mode == "single":
        return [(start, 0)]
    if mode == "cover" and start == 0:
        return [(0, 1)]
    slots = [(start, 0)]
    if start + 1 < page_count:
        slots.append((start + 1, 1))
    return slots


def spread_neighbor(index: int, delta: int, mode: str) -> int:
    start = spread_start(index, mode)
    if mode == "single":
        return start + delta
    if mode == "cover":
        if delta > 0:
            return 1 if start == 0 else start + 2
        return 0 if start <= 1 else start - 2
    return start + 2 * delta


class PreviewRenderWorker(QRunnable):
    def __init__(
        self,
        request_id: int,
        path: Path,
        page_index: int,
        match: TextMatch,
        zoom: float,
        fit_width: bool,
        fit_page: bool,
        available_width: int,
        available_height: int,
        highlight_color: str,
        password: str | None = None,
        trim_box: bool = False,
        layout_mode: str = "single",
        background: str = "#ffffff",
        native=None,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.path = path
        self.page_index = page_index
        self.match = match
        self.zoom = zoom
        self.fit_width = fit_width
        self.fit_page = fit_page
        self.available_width = available_width
        self.available_height = available_height
        self.highlight_color = highlight_color
        self.password = password
        self.trim_box = trim_box
        self.layout_mode = layout_mode
        self.background = background
        self.native = native
        self.cancel_event = Event()
        self.signals = PreviewRenderSignals()

    @Slot()
    def run(self) -> None:
        if self.native is not None:
            self._render_docx()
            return
        try:
            with fitz.open(self.path) as document:
                if document.needs_pass and (self.password is None or not document.authenticate(self.password)):
                    raise PermissionError("The PDF requires a valid password.")
                page_count = document.page_count
                loaded = []
                for index, slot in spread_slots(self.page_index, page_count, self.layout_mode):
                    page = document.load_page(index)
                    offset = fitz.Point(0, 0)
                    if self.trim_box:
                        crop = page.cropbox
                        trim = page.trimbox & crop
                        if not trim.is_empty and not trim.is_infinite and trim.is_valid:
                            # This worker owns an isolated, unsaved document. Crop it
                            # in memory so rasterization and selectable text share
                            # the same rotated coordinate system and page origin.
                            page.set_cropbox(trim)
                            offset = crop.top_left - trim.top_left
                    loaded.append((index, slot, page, offset))
                paired = self.layout_mode != "single"
                slot_width = max(page.rect.width for _, _, page, _ in loaded)
                total_width = slot_width * 2 if paired else slot_width
                total_height = max(page.rect.height for _, _, page, _ in loaded)
                zoom = self.zoom
                if self.fit_page:
                    zoom = min(self.available_width / total_width, self.available_height / total_height)
                elif self.fit_width:
                    zoom = min(3.0, max(0.35, max(200, self.available_width) / total_width))
                rendered = []
                for index, slot, page, offset in loaded:
                    # Pages meet at the spine and are centred vertically; coordinates are PDF points.
                    x = 0.0 if not paired else (slot_width - page.rect.width if slot == 0 else slot_width)
                    y = (total_height - page.rect.height) / 2 if paired else 0.0
                    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                    rendered.append((index, x, y, offset, page.rotation_matrix, extract_page_text(page), pix))
            # Rasterized pages may round up by a pixel; never crop them.
            canvas_width = max([round(total_width * zoom)]
                               + [round(x * zoom) + pix.width for _, x, _, _, _, _, pix in rendered])
            canvas_height = max([round(total_height * zoom)]
                                + [round(y * zoom) + pix.height for _, _, y, _, _, _, pix in rendered])
            image = QImage(max(1, canvas_width), max(1, canvas_height), QImage.Format.Format_RGB888)
            image.fill(QColor(self.background))
            painter = QPainter(image)
            color = QColor(self.highlight_color)
            color.setAlpha(105)
            texts = []
            for index, x, y, offset, rotation, text, pix in rendered:
                page_image = QImage(
                    pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888,
                )
                painter.drawImage(round(x * zoom), round(y * zoom), page_image)
                texts.append((text, x, y))
                painter.save()
                painter.translate(round(x * zoom), round(y * zoom))
                painter.setPen(Qt.PenStyle.NoPen)
                # One path per page: touching character boxes that overlap by a rounded pixel must
                # not blend twice and leave darker seams inside a highlighted word.
                shape = QPainterPath()
                shape.setFillRule(Qt.FillRule.WindingFill)
                for highlight in self.match.highlights:
                    if highlight.page_index != index:
                        continue
                    for x0, y0, x1, y1 in highlight.rectangles:
                        rectangle = fitz.Rect(x0, y0, x1, y1)
                        rectangle += (offset.x, offset.y, offset.x, offset.y)
                        x0, y0, x1, y1 = rectangle * rotation
                        # Round the edges outwards (not the width down) so neighbouring characters meet.
                        left, top = math.floor(x0 * zoom), math.floor(y0 * zoom)
                        right, bottom = math.ceil(x1 * zoom), math.ceil(y1 * zoom)
                        shape.addRect(left, top, max(1, right - left), max(1, bottom - top))
                painter.fillPath(shape, color)
                painter.restore()
            painter.end()
            page_text = merge_page_texts(texts) if paired else texts[0][0]
        except (fitz.FileDataError, fitz.EmptyFileError, OSError, ValueError):
            self.signals.failed.emit(self.request_id)
            return
        finally:
            self.password = None
        self.signals.finished.emit(self.request_id, image, page_count, zoom, page_text)

    def _render_docx(self):
        native = self.native
        provisional = native.provisional is not None
        try:
            if provisional:
                index, frame = native.provisional
                base = QImage.fromData(frame.png, "PNG")
                sizes = {index: (base.width() / 1.5, base.height() / 1.5)}
                slots = [(index, 0)]
            else:
                slots = spread_slots(self.page_index, native.page_count, self.layout_mode)
                sizes = {index: native.sizes[index] for index, _ in slots}
            paired = not provisional and self.layout_mode != "single"
            slot_width = max(width for width, _ in sizes.values())
            total_width = slot_width * (2 if paired else 1)
            total_height = max(height for _, height in sizes.values())
            zoom = self.zoom
            if self.fit_page:
                zoom = min(self.available_width / total_width, self.available_height / total_height)
            elif self.fit_width:
                zoom = min(3.0, max(0.35, max(200, self.available_width) / total_width))
            placements = {}
            for index, slot in slots:
                width, height = sizes[index]
                x = 0 if not paired else slot_width - width if slot == 0 else slot_width
                y = (total_height - height) / 2 if paired else 0
                placements[index] = (x, y, width, height)
            canvas_size = (max(1, math.ceil(total_width * zoom)), max(1, math.ceil(total_height * zoom)))
            if provisional:
                frames = {index: frame}
            else:
                dpr = min(3.0, max(1.0, math.ceil(zoom * 2) / 2))
                cached = native.cached_pages(sizes, self.cancel_event)
                if len(cached) == len(sizes) and (self.fit_width or self.fit_page):
                    frames = cached
                else:
                    if cached and (len(cached) < len(sizes) or any(page.dpr < dpr for page in cached.values())):
                        available = {index: placements[index] for index in cached}
                        image, text = self._compose_docx(cached, available, canvas_size, zoom)
                        self.signals.cached.emit(self.request_id, image, native.page_count, zoom, text)
                    frames = native.render(sizes, dpr, self.cancel_event)
            image, text = self._compose_docx(frames, placements, canvas_size, zoom)
            self.signals.finished.emit(self.request_id, image, native.page_count, zoom, text)
        except (ConversionCancelled, WordConversionError, OSError, ValueError, IndexError):
            self.signals.failed.emit(self.request_id)

    def _compose_docx(self, frames, placements, canvas_size, zoom):
        image = QImage(*canvas_size, QImage.Format.Format_RGB888)
        image.fill(QColor(self.background))
        color = QColor(self.highlight_color)
        color.setAlpha(105)
        texts = []
        with QPainter(image) as painter:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            for index, (x, y, width, height) in placements.items():
                page = frames[index]
                raster = QImage.fromData(page.png, "PNG")
                if raster.isNull():
                    raise ValueError("DOCX preview image is invalid.")
                painter.drawImage(QRectF(x * zoom, y * zoom, width * zoom, height * zoom), raster)
                shape = QPainterPath()
                shape.setFillRule(Qt.FillRule.WindingFill)
                for highlight in self.match.highlights:
                    if highlight.page_index == index:
                        for left, top, right, bottom in highlight.rectangles:
                            shape.addRect((x + left) * zoom, (y + top) * zoom,
                                          (right - left) * zoom, (bottom - top) * zoom)
                painter.fillPath(shape, color)
                if page.text is not None:
                    texts.append((page_text_from_layout(page.text), x, y))
        return image, merge_page_texts(texts) if texts else None


class PdfPreview(QWidget):
    rendered = Signal()
    match_shown = Signal(str, object)

    def __init__(self, parent: QWidget | None = None, *, passwords: PdfPasswords | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("pdfPreview")
        self._passwords = passwords
        self._native = None
        self._path: Path | None = None
        self._match: TextMatch | None = None
        self._page_index = 0
        self._page_count = 0
        self._zoom = 1.4
        self._fit_width = True
        self._fit_page = False
        self._presentation_mode = False
        self._layout_mode = "single"
        self._language = "en"
        self._highlight_color = "#ffe128"
        self._request_id = 0
        self._page_ready = False
        self._displayed_page = None
        self._last_render_key = None
        self._pending_png: tuple[QImage, QByteArray] | None = None
        self._copy_attempts = 0
        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.timeout.connect(self._write_page_clipboard)
        self._workers: dict[int, PreviewRenderWorker] = {}
        self._thread_pool = QThreadPool.globalInstance()
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(120)
        self._resize_timer.timeout.connect(self._render)

        self.previous_button = SettingsButton("previous_page")
        self.next_button = SettingsButton("next_page")
        self.zoom_out_button = SettingsButton("zoom_out")
        self.zoom_in_button = SettingsButton("zoom_in")
        self.fit_button = SettingsButton("fit_width")
        self.fit_page_button = SettingsButton("fit_page")
        self.trim_box_button = SettingsButton("trim_box", checkable=True)
        self.select_text_button = SettingsButton("select_text", checkable=True)
        self.select_text_button.setChecked(True)
        self.copy_page_button = SettingsButton("copy_page")
        self.page_label = QLabel()

        self.status_controls = QWidget(self)
        self.status_controls.setObjectName("previewStatusControls")
        status_layout = QHBoxLayout(self.status_controls)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(SettingsButton.SPACING)
        for button in (self.zoom_out_button, self.zoom_in_button, self.fit_button, self.fit_page_button):
            status_layout.addWidget(button)
        status_layout.addSpacing(8)
        status_layout.addWidget(self.previous_button)
        status_layout.addWidget(self.page_label)
        status_layout.addWidget(self.next_button)
        self.status_controls.hide()

        self.image_label = SelectablePageLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.scroll_area = QScrollArea()
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll_area.setWidget(self.image_label)
        self.scroll_area.setWidgetResizable(False)
        self.loading_overlay = QWidget(self.scroll_area.viewport())
        self.loading_overlay.setAutoFillBackground(True)
        loading_layout = QVBoxLayout(self.loading_overlay)
        loading_layout.addStretch()
        self.loading_indicator = BusyIndicator()
        loading_layout.addWidget(self.loading_indicator, 0, Qt.AlignmentFlag.AlignHCenter)
        self.loading_label = QLabel()
        self.loading_label.setWordWrap(True)
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_layout.addWidget(self.loading_label)
        loading_layout.addStretch()
        self.loading_overlay.hide()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocusProxy(self.image_label)
        self.scroll_area.setFocusProxy(self.image_label)
        for surface in (self.scroll_area, self.scroll_area.viewport(), self.image_label):
            surface.installEventFilter(self)
        self.waiting_page = QWidget()
        waiting_layout = QVBoxLayout(self.waiting_page)
        waiting_layout.addStretch()
        self.busy_indicator = BusyIndicator()
        waiting_layout.addWidget(self.busy_indicator, 0, Qt.AlignmentFlag.AlignHCenter)
        self.waiting_label = QLabel()
        self.waiting_label.setWordWrap(True)
        self.waiting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        waiting_layout.addWidget(self.waiting_label)
        waiting_layout.addStretch()
        self.pages = QStackedWidget()
        self.pages.addWidget(self.scroll_area)
        self.pages.addWidget(self.waiting_page)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.pages, 1)

        self.previous_button.clicked.connect(lambda: self._move_page(-1))
        self.next_button.clicked.connect(lambda: self._move_page(1))
        self.zoom_out_button.clicked.connect(lambda: self._change_zoom(0.8))
        self.zoom_in_button.clicked.connect(lambda: self._change_zoom(1.25))
        self.fit_button.clicked.connect(self._fit)
        self.fit_page_button.clicked.connect(self._fit_entire_page)
        self.trim_box_button.toggled.connect(self._trim_box_changed)
        self.select_text_button.toggled.connect(self.image_label.set_selection_mode)
        self.copy_page_button.clicked.connect(self._copy_page)
        self.image_label.selection_dragged.connect(
            lambda x, y: self.scroll_area.ensureVisible(x, y, 16, 16)
        )
        self.set_language(self._language)
        self.clear()

    def set_language(self, language: str) -> None:
        self._language = language
        self.previous_button.setToolTip(translate(language, "previous_page"))
        self.next_button.setToolTip(translate(language, "next_page"))
        self.zoom_out_button.setToolTip(translate(language, "zoom_out") + " (Ctrl+-)")
        self.zoom_in_button.setToolTip(translate(language, "zoom_in") + " (Ctrl++)")
        self.fit_button.setToolTip(translate(language, "fit"))
        self.fit_page_button.setToolTip(translate(language, "fit_page") + " (Ctrl+0)")
        self.trim_box_button.setToolTip(translate(language, "trim_box"))
        self.copy_page_button.setToolTip(translate(language, "copy_page"))
        self.image_label.set_language(language)
        self._update_controls()
        self._update_page_label()

    def set_highlight_color(self, color: str) -> None:
        parsed = QColor(color)
        if not parsed.isValid():
            return
        self._highlight_color = parsed.name()
        if self._path is not None:
            self._render()

    def clear(self) -> None:
        for worker in self._workers.values():
            if worker.native is not None:
                worker.cancel_event.set()
        self._displayed_page = None
        self._last_render_key = None
        self.loading_overlay.hide()
        self.pages.setCurrentWidget(self.scroll_area)
        self._page_ready = False
        self._copy_timer.stop()
        self._pending_png = None
        self._request_id += 1
        self._resize_timer.stop()
        self._path = None
        self._native = None
        self._match = None
        self._page_index = 0
        self._page_count = 0
        self.image_label.clear()
        self.page_label.clear()
        self._update_controls()

    def show_pending(self, text: str, *, animate: bool = True) -> None:
        self.clear()
        self.waiting_label.setText(text)
        self.busy_indicator.setVisible(animate)
        self.pages.setCurrentWidget(self.waiting_page)

    def update_pending(self, text: str) -> None:
        if self.pages.currentWidget() is self.waiting_page:
            self.waiting_label.setText(text)

    def view_state(self) -> tuple[bool, bool, float]:
        return self._fit_width, self._fit_page, self._zoom

    def restore_view(self, state: tuple[bool, bool, float], page: int | None = None) -> None:
        """Re-apply a saved zoom mode, optionally jumping to a page of the loaded document."""
        self._fit_width, self._fit_page, self._zoom = state
        if self._path is None:
            return
        if page is not None:
            self._page_index = page
        self._update_controls()
        self._update_page_label()
        self._render()

    def show_match(self, path: str, match: TextMatch, page: int | None = None, *, native=None) -> None:
        if self._presentation_mode and self._page_ready and self._path is not None:
            # Swap pages in place: keep the current image on screen until the new
            # one is ready instead of blanking and flashing a loading overlay.
            self._path = Path(path)
            self._match = match
            self._native = native
            self._page_index = match.start_page if page is None else page
            self._fit_width, self._fit_page = False, True
            self._update_controls()
            self._update_page_label()
            self._render()
            self.match_shown.emit(path, match)
            return
        if self._path == Path(path) and self._match == match and self._native is native:
            if self._page_index != match.start_page:
                self._page_index = match.start_page
                self._update_controls()
                self._update_page_label()
                self._render()
            self.match_shown.emit(path, match)
            return
        self.clear()
        self._path = Path(path)
        self._match = match
        self._native = native
        self._page_index = match.start_page if page is None else page
        self._fit_width = not self._presentation_mode
        self._fit_page = self._presentation_mode
        self._update_controls()
        self._update_page_label()
        self._render()
        self.match_shown.emit(path, match)

    def eventFilter(self, watched, event) -> bool:
        if (watched is self.scroll_area.viewport() and event.type() == QEvent.Type.Resize
                and (self._fit_width or self._fit_page) and self._path is not None):
            self._resize_timer.start()
        if watched is self.scroll_area.viewport() and event.type() == QEvent.Type.Resize:
            self.loading_overlay.setGeometry(self.scroll_area.viewport().rect())
        if event.type() == QEvent.Type.MouseButtonPress:
            self.image_label.setFocus(Qt.FocusReason.MouseFocusReason)
        if event.type() == QEvent.Type.KeyPress and self._handle_page_key(event):
            return True
        return super().eventFilter(watched, event)

    def _handle_page_key(self, event) -> bool:
        if event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return False
        delta = {
            Qt.Key.Key_Left: -1, Qt.Key.Key_PageUp: -1,
            Qt.Key.Key_Right: 1, Qt.Key.Key_PageDown: 1,
        }.get(event.key())
        if delta is None:
            return False
        self._move_page(delta)
        event.accept()
        return True

    def keyPressEvent(self, event) -> None:
        if not self._handle_page_key(event):
            super().keyPressEvent(event)

    def _move_page(self, delta: int) -> None:
        if self._native is not None and self._native.provisional is not None:
            return
        target = spread_neighbor(self._page_index, delta, self._layout_mode)
        if 0 <= target < self._page_count:
            self._page_index = target
            self._update_controls()
            self._update_page_label()
            self._render()

    def _change_zoom(self, factor: float) -> None:
        self._fit_width = False
        self._fit_page = False
        self._zoom = min(5.0, max(0.35, self._zoom * factor))
        self._render()

    def _fit(self) -> None:
        self._fit_width = True
        self._fit_page = False
        self._render()

    def _actual_size(self) -> None:
        self._fit_width = False
        self._fit_page = False
        # PDF units are 1/72 inch; Qt widget dimensions use logical pixels.
        self._zoom = self.logicalDpiX() / (96.0 if self._native else 72.0)
        self._render()

    def _fit_entire_page(self, *, defer: bool = False) -> None:
        self._fit_width = False
        self._fit_page = True
        if defer:
            self._resize_timer.start()
        else:
            self._render()

    def set_layout_mode(self, mode: str) -> None:
        """Show one page, facing pages, or facing pages with the first page alone."""
        if mode not in LAYOUT_MODES or mode == self._layout_mode:
            return
        self._layout_mode = mode
        self._render()

    def _trim_box_changed(self, _checked: bool) -> None:
        self._render()

    def _render(self) -> None:
        if self._path is None or self._match is None:
            return
        self._resize_timer.stop()
        if self._native is None or self._native.provisional is None:
            self._page_index = spread_start(self._page_index, self._layout_mode)
        viewport = self.scroll_area.viewport()
        size = self.scroll_area.maximumViewportSize() if self._fit_page else viewport.size()
        available_width = max(1, size.width() - 24)
        available_height = max(1, size.height() - 24)
        render_key = (
            self._path, self._match, self._page_index,
            self._fit_width, self._fit_page,
            None if self._fit_width or self._fit_page else self._zoom,
            available_width, available_height, self._highlight_color,
            self.trim_box_button.isChecked(), self._layout_mode,
        )
        if render_key == self._last_render_key:
            return
        self._last_render_key = render_key
        self._page_ready = False
        self._request_id += 1
        request_id = self._request_id
        self.image_label.set_page_text(None)
        self._update_controls()
        self.loading_label.setText(translate(self._language, 'preview_loading',
            name=self._path.name, page=self._page_index + 1,
        ))
        self.loading_indicator.show()
        self.loading_overlay.setGeometry(viewport.rect())
        if self._displayed_page != (self._path, self._page_index) and not (
            self._presentation_mode and self.image_label.pixmap() is not None
            and not self.image_label.pixmap().isNull()
        ):
            self.loading_overlay.show()
            self.loading_overlay.raise_()
        else:
            self.loading_overlay.hide()
        worker = PreviewRenderWorker(
            request_id,
            self._path,
            self._page_index,
            self._match,
            self._zoom,
            self._fit_width,
            self._fit_page,
            available_width,
            available_height,
            self._highlight_color,
            password=self._passwords.get(self._path) if self._passwords is not None else None,
            trim_box=self.trim_box_button.isChecked(),
            layout_mode=self._layout_mode,
            background=self.palette().color(QPalette.ColorRole.Window).name(),
            native=self._native,
        )
        worker.signals.finished.connect(self._render_finished)
        worker.signals.cached.connect(self._show_render)
        worker.signals.failed.connect(self._render_failed)
        self._workers[request_id] = worker
        self._thread_pool.start(worker)

    def _render_finished(
        self, request_id: int, image: QImage, page_count: int, zoom: float, page_text: PageText
    ) -> None:
        self._workers.pop(request_id, None)
        if self._show_render(request_id, image, page_count, zoom, page_text):
            self.rendered.emit()

    def _show_render(
        self, request_id: int, image: QImage, page_count: int, zoom: float, page_text: PageText | None
    ) -> bool:
        if request_id != self._request_id:
            return False
        self._page_count = page_count
        self._displayed_page = (self._path, self._page_index)
        self.loading_overlay.hide()
        self._zoom = zoom
        self._page_ready = True
        self.image_label.setPixmap(QPixmap.fromImage(image))
        self.image_label.adjustSize()
        self.image_label.set_page_text(page_text, zoom)
        self._update_controls()
        self._update_page_label()
        return True

    def _render_failed(self, request_id: int) -> None:
        self._workers.pop(request_id, None)
        if request_id == self._request_id:
            self._last_render_key = None
            self._displayed_page = None
            self.loading_indicator.hide()
            self.loading_label.setText(translate(self._language, 'preview_render_failed'))
            self.loading_overlay.show()
            self.loading_overlay.raise_()
            self._page_ready = False
            self.image_label.clear()
            self._update_controls()

    def _copy_page(self) -> None:
        if not self._page_ready:
            return
        image = self.image_label.pixmap().toImage()
        png = QByteArray()
        buffer = QBuffer(png)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer, "PNG"):
            return
        buffer.close()
        self._copy_timer.stop()
        self._pending_png = (image, png)
        self._copy_attempts = 0
        self._write_page_clipboard()

    def _write_page_clipboard(self) -> None:
        if self._pending_png is None:
            return
        image, png = self._pending_png
        mime = QMimeData()
        mime.setData("image/png", png)
        mime.setImageData(image)
        clipboard = QApplication.clipboard()
        clipboard.setMimeData(mime)
        self._copy_attempts += 1
        if sys.platform == "win32" and not clipboard.ownsClipboard() and self._copy_attempts < 10:
            self._copy_timer.start(100)
        else:
            self._pending_png = None

    def _update_page_label(self) -> None:
        if self._path is None:
            self.page_label.clear()
            return
        if self._native is not None and self._native.provisional is not None:
            self.page_label.setText(translate(self._language, "provisional_page", page=self._page_index + 1))
            return
        slots = spread_slots(self._page_index, self._page_count or self._page_index + 2, self._layout_mode)
        pages = [number + 1 for number, _ in slots]
        page = pages[0] if len(pages) == 1 else f"{pages[0]}–{pages[-1]}"
        total: int | str = self._page_count if self._page_count else "…"
        self.page_label.setText(
            translate(self._language, "page", page=page, total=total)
        )

    def _update_controls(self) -> None:
        has_page = self._path is not None and self._match is not None
        self.copy_page_button.setEnabled(has_page and self._page_ready)
        self.select_text_button.setEnabled(has_page and self.image_label.has_text())
        key = "select_text" if not has_page or self.image_label.has_text() else "no_selectable_text"
        self.select_text_button.setToolTip(translate(self._language, key))
        self.previous_button.setEnabled(
            has_page and self._page_count > 0 and spread_neighbor(self._page_index, -1, self._layout_mode) >= 0
            and spread_start(self._page_index, self._layout_mode) > 0
            and not (self._native and self._native.provisional)
        )
        self.next_button.setEnabled(
            has_page and spread_neighbor(self._page_index, 1, self._layout_mode) < self._page_count
        )
        self.zoom_out_button.setEnabled(has_page)
        self.zoom_in_button.setEnabled(has_page)
        self.fit_button.setEnabled(has_page)
        self.fit_page_button.setEnabled(has_page)
        self.trim_box_button.setEnabled(has_page and self._native is None)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if (self._fit_width or self._fit_page) and self._path is not None:
            self._resize_timer.start()
