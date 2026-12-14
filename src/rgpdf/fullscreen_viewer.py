# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

from PySide6.QtCore import QByteArray, QPoint, QSettings, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget,
    QWidgetAction,
)

from rgpdf.buttons import SettingsButton
from rgpdf.i18n import translate
from rgpdf.preview import LAYOUT_MODES, PdfPreview


class ResultsPanel(QWidget):
    """Frameless floating panel: flat rounded frame, slim drag header, resizable from any edge."""

    def __init__(self, viewer: QWidget, title: str, hide_callback, mode_callback, mode_tips: dict[str, str]) -> None:
        super().__init__(viewer, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("fullScreenResultsPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(title)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(self.EDGE, self.EDGE, self.EDGE, self.EDGE)
        self.frame = QFrame()
        self.frame.setObjectName("resultsPanelFrame")
        self.frame.setCursor(Qt.CursorShape.ArrowCursor)  # Children must not inherit the edge-resize cursor.
        self.frame.setStyleSheet(
            "QFrame#resultsPanelFrame { background: palette(window);"
            " border: 1px solid palette(mid); border-radius: 10px; }"
        )
        outer.addWidget(self.frame)
        grid = QGridLayout(self.frame)
        grid.setContentsMargins(6, 4, 6, 6)
        grid.setSpacing(4)
        header = _DragHeader(self)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(6, 0, 0, 0)
        label = QLabel(title)
        label.setStyleSheet("font-weight: 600; background: transparent; border: 0;")
        header_layout.addWidget(label, 1)
        self.mode_buttons: dict[str, SettingsButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        for mode in LAYOUT_MODES:
            button = SettingsButton(f"page_{mode}", checkable=True)
            button.setFixedSize(26, 26)
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.setToolTip(mode_tips[mode])
            button.clicked.connect(lambda _checked=False, value=mode: mode_callback(value))
            group.addButton(button)
            header_layout.addWidget(button)
            self.mode_buttons[mode] = button
        self.mode_buttons["single"].setChecked(True)
        close = SettingsButton("close_tab")
        close.setFixedSize(26, 26)
        close.setCursor(Qt.CursorShape.ArrowCursor)
        close.setToolTip("F9")
        close.clicked.connect(hide_callback)
        header_layout.addWidget(close)
        grid.addWidget(header, 0, 0)
        self.grid = grid
        self.setMouseTracking(True)

    EDGE = 6  # Transparent resize border around the frame.

    def set_content(self, widget: QWidget) -> None:
        self.grid.addWidget(widget, 1, 0)
        widget.show()

    def paintEvent(self, event) -> None:
        # Fully transparent pixels let mouse clicks fall through on Windows; a
        # near-invisible fill keeps the resize border hit-testable.
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

    def _edges(self, pos) -> Qt.Edge:
        edges = Qt.Edge(0)
        if pos.x() < self.EDGE:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - self.EDGE:
            edges |= Qt.Edge.RightEdge
        if pos.y() < self.EDGE:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - self.EDGE:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mouseMoveEvent(self, event) -> None:
        edges = self._edges(event.position().toPoint())
        horizontal = bool(edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge))
        vertical = bool(edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge))
        diagonal_back = edges in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
        if horizontal and vertical:
            shape = Qt.CursorShape.SizeFDiagCursor if diagonal_back else Qt.CursorShape.SizeBDiagCursor
        elif horizontal:
            shape = Qt.CursorShape.SizeHorCursor
        elif vertical:
            shape = Qt.CursorShape.SizeVerCursor
        else:
            shape = Qt.CursorShape.ArrowCursor
        self.setCursor(shape)

    def leaveEvent(self, event) -> None:
        self.unsetCursor()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        edges = self._edges(event.position().toPoint())
        handle = self.windowHandle()
        if event.button() == Qt.MouseButton.LeftButton and edges and handle is not None:
            handle.startSystemResize(edges)
            event.accept()
            return
        super().mousePressEvent(event)


class _DragHeader(QWidget):
    def __init__(self, panel: QWidget) -> None:
        super().__init__(panel.frame if hasattr(panel, "frame") else panel)
        self._panel = panel
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._panel.windowHandle()
            if handle is not None:
                handle.startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)


HIGHLIGHT_COLORS = ("#ffe128", "#8ee6a1", "#7dddf2", "#f7a8ca", "#ffb36b")


class _ToolsGrip(QWidget):
    """Dotted handle that drags the floating toolbar."""

    def __init__(self, bar: QWidget) -> None:
        super().__init__(bar)
        self._bar = bar
        self.setFixedSize(14, 30)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.palette().mid())
        for x in (4, 8):
            for y in (9, 14, 19):
                painter.drawRect(x, y, 2, 2)

    def mousePressEvent(self, event) -> None:
        handle = self._bar.windowHandle()
        if event.button() == Qt.MouseButton.LeftButton and handle is not None:
            handle.startSystemMove()
            event.accept()
            return
        super().mousePressEvent(event)


class ToolsBar(QWidget):
    """Floating flat toolbar: text/image copy, crop, highlight colour and page number."""

    BUTTON = 30

    def __init__(self, viewer: QWidget, preview: PdfPreview, language: str, choose_color, color: str) -> None:
        super().__init__(viewer, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("fullScreenToolsBar")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._language = language
        self._choose_color = choose_color
        self._color = color
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame = QFrame()
        frame.setObjectName("toolsBarFrame")
        frame.setCursor(Qt.CursorShape.ArrowCursor)
        frame.setStyleSheet(
            "QFrame#toolsBarFrame { background: palette(window);"
            " border: 1px solid palette(mid); border-radius: 10px; }"
        )
        outer.addWidget(frame)
        row = QHBoxLayout(frame)
        row.setContentsMargins(4, 3, 6, 3)
        row.setSpacing(4)
        row.addWidget(_ToolsGrip(self))
        self.highlight_button = SettingsButton("highlighter")
        self.highlight_button.setToolTip(translate(language, "highlight_settings"))
        self.highlight_button.clicked.connect(self._show_colors)
        self.buttons = [
            preview.select_text_button, preview.copy_page_button, preview.trim_box_button, self.highlight_button,
        ]
        navigation = [preview.previous_button, preview.next_button]
        for button in self.buttons:
            row.addWidget(button)
        divider = QFrame()
        divider.setFixedSize(1, 18)
        divider.setStyleSheet("background: palette(mid); border: 0;")
        row.addWidget(divider)
        row.addWidget(preview.previous_button)
        preview.page_label.setMinimumWidth(96)
        preview.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.page_label.setStyleSheet("background: transparent; border: 0;")
        row.addWidget(preview.page_label)
        row.addWidget(preview.next_button)
        for button in self.buttons + navigation:
            button.setFixedSize(self.BUTTON, self.BUTTON)
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.set_color(color)

    def set_color(self, color: str) -> None:
        self._color = QColor(color).name()
        self.highlight_button.icon_foreground = QColor(self._color)
        self.highlight_button.update()

    def _show_colors(self) -> None:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        panel = QWidget()
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        for color in HIGHLIGHT_COLORS:
            swatch = QToolButton()
            swatch.setFixedSize(26, 26)
            swatch.setCursor(Qt.CursorShape.ArrowCursor)
            border = "2px solid palette(highlight)" if color == self._color else "1px solid palette(mid)"
            swatch.setStyleSheet(
                f"QToolButton {{ background-color: {color}; border: {border}; border-radius: 6px; }}"
            )
            swatch.setToolTip(color.upper())
            swatch.clicked.connect(lambda _c=False, value=color: (menu.close(), self._choose_color(value)))
            layout.addWidget(swatch)
        custom = SettingsButton("custom_color")
        custom.setFixedSize(26, 26)
        custom.setToolTip(translate(self._language, "custom_color"))
        custom.clicked.connect(lambda: (menu.close(), self._pick_custom()))
        layout.addWidget(custom)
        action = QWidgetAction(menu)
        action.setDefaultWidget(panel)
        menu.addAction(action)
        menu.popup(self.highlight_button.mapToGlobal(QPoint(0, self.highlight_button.height() + 4)))

    def _pick_custom(self) -> None:
        color = QColorDialog.getColor(QColor(self._color), self.parentWidget(), translate(self._language, "custom_color"))
        if color.isValid():
            self._choose_color(color.name())


class FullScreenViewer(QWidget):
    """Fullscreen layer over the main window.

    The main window is never resized or reparented, so closing the layer
    simply reveals the untouched window with its original zoom and layout.
    """

    closed = Signal()

    def __init__(self, tab, owner: QWidget, settings: QSettings) -> None:
        super().__init__(owner, Qt.WindowType.Window)
        source = tab.preview
        next_match = tab.next_match
        self.tab = tab
        self.settings = settings
        self.setObjectName("fullScreenViewer")
        self.source = source
        self._saved_view = source.view_state()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.preview = PdfPreview(self, passwords=source._passwords)
        self.preview._presentation_mode = True
        self.preview._fit_width, self.preview._fit_page = False, True
        self.preview.set_language(source._language)
        self.preview.set_highlight_color(source._highlight_color)
        # Inherit the preview modes chosen in the main window.
        self.preview.trim_box_button.setChecked(source.trim_box_button.isChecked())
        self.preview.select_text_button.setChecked(source.select_text_button.isChecked())
        layout.addWidget(self.preview)
        self.setFocusProxy(self.preview.image_label)
        self.shortcut_actions: list[QAction] = []
        bindings = (
            (["Esc", "F11"], self.close),
            (["F3"], lambda: next_match(1)),
            (["Alt+F3"], lambda: next_match(-1)),
            (["Ctrl++", "Ctrl+="], lambda: self.preview._change_zoom(1.25)),
            (["Ctrl+-"], lambda: self.preview._change_zoom(0.8)),
            (["Ctrl+0"], lambda: self.preview._fit_entire_page()),
            (["Ctrl+Alt+0"], lambda: self.preview._actual_size()),
            (["F9"], self.toggle_results),
            (["F8"], self.toggle_tools),
            (["1"], lambda: self.set_layout_mode("single")),
            (["2"], lambda: self.set_layout_mode("spread")),
            (["3"], lambda: self.set_layout_mode("cover")),
        )
        for keys, callback in bindings:
            action = QAction(self)
            action.setShortcuts([QKeySequence(key) for key in keys])
            action.triggered.connect(lambda _checked=False, cb=callback: cb())
            self.addAction(action)
            self.shortcut_actions.append(action)
        source.match_shown.connect(self._mirror_match)
        # The files/matches panes move into a floating panel; they return to the
        # main window while this layer still covers it, so nothing flashes.
        language = source._language
        tips = {mode: translate(language, f"layout_{mode}") for mode in LAYOUT_MODES}
        self.results_panel = ResultsPanel(
            self, f"{tab.t('files')} / {tab.t('matches')}", self.toggle_results, self.set_layout_mode, tips,
        )
        self.tools_bar = ToolsBar(self, self.preview, language, self.set_highlight_color, tab.highlight_color.name())
        for button in self.tools_bar.buttons + [self.preview.previous_button, self.preview.next_button]:
            button.clicked.connect(self._refocus)
        self.results = tab.detach_results()
        self.results_panel.set_content(self.results)
        geometry = settings.value(self.GEOMETRY_KEY)
        if not (isinstance(geometry, QByteArray) and self.results_panel.restoreGeometry(geometry)):
            self.results_panel.resize(440, 640)

    GEOMETRY_KEY = "fullscreen/results_geometry"
    LAYOUT_KEY = "fullscreen/page_layout"

    def set_layout_mode(self, mode: str) -> None:
        self.results_panel.mode_buttons[mode].setChecked(True)
        self.preview.set_layout_mode(mode)
        self.settings.setValue(self.LAYOUT_KEY, mode)
        self.preview.image_label.setFocus()

    def set_highlight_color(self, value: str) -> None:
        color = QColor(value)
        if not color.isValid():
            return
        self.tab.host._set_highlight_color(color.name())
        self.preview.set_highlight_color(color.name())
        self.tools_bar.set_color(color.name())
        self._refocus()

    def _refocus(self) -> None:
        QTimer.singleShot(0, self._restore_focus)

    def _restore_focus(self) -> None:
        self.activateWindow()
        self.preview.image_label.setFocus()

    def toggle_tools(self) -> None:
        self.tools_bar.setVisible(not self.tools_bar.isVisible())
        self.preview.image_label.setFocus()

    def toggle_results(self) -> None:
        self.results_panel.setVisible(not self.results_panel.isVisible())
        self.preview.image_label.setFocus()

    def start(self) -> None:
        source = self.source
        if source._path is not None and source._match is not None:
            self._mirror_match(str(source._path), source._match, source._page_index)
        mode = self.settings.value(self.LAYOUT_KEY, "single", type=str)
        if mode in LAYOUT_MODES and mode != "single":
            self.results_panel.mode_buttons[mode].setChecked(True)
            self.preview._layout_mode = mode
        self.showFullScreen()
        if not self.results_panel.testAttribute(Qt.WidgetAttribute.WA_Moved):
            self.results_panel.move(self.x() + 24, self.y() + 60)
        self.results_panel.show()
        self.tools_bar.adjustSize()
        self.tools_bar.move(self.x() + (self.width() - self.tools_bar.width()) // 2, self.y() + 16)
        self.tools_bar.show()
        self.preview.image_label.setFocus()

    def _mirror_match(self, path: str, match, page=None) -> None:
        if self.source._native is not None:
            self.preview.show_match(path, match, page, native=self.source._native)
        elif page is None:
            self.preview.show_match(path, match)
        else:
            self.preview.show_match(path, match, page)

    def closeEvent(self, event) -> None:
        try:
            self.source.match_shown.disconnect(self._mirror_match)
        except (RuntimeError, TypeError):
            pass
        # F3 inside the layer drives the main preview and resets its zoom mode;
        # put back what it was before entering fullscreen.
        page = self.preview._page_index if self.preview._path == self.source._path else None
        self.source.restore_view(self._saved_view, page)
        self.settings.setValue(self.GEOMETRY_KEY, self.results_panel.saveGeometry())
        self.results_panel.hide()
        self.tools_bar.hide()
        self.results.setParent(None)
        self.tab.attach_results()
        super().closeEvent(event)
        self.closed.emit()
