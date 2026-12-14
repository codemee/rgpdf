# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from PySide6.QtCore import QEvent, QLineF, Qt, Signal
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import QFrame, QStackedWidget, QTabBar, QToolBar, QVBoxLayout
from rgpdf.buttons import SettingsButton


class FolderTabBar(QTabBar):
    """Keep folder tabs at a compact, consistent height."""

    ROW_HEIGHT = 32

    def sizeHint(self):
        size = super().sizeHint()
        size.setHeight(max(size.height(), self.ROW_HEIGHT))
        return size

    def minimumSizeHint(self):
        size = super().minimumSizeHint()
        size.setHeight(max(size.height(), self.ROW_HEIGHT))
        return size

    def paintEvent(self, event):
        super().paintEvent(event)
        active = self.currentIndex()
        with QPainter(self) as painter:
            color = self.palette().color(QPalette.ColorRole.Mid)
            color.setAlphaF(0.42)
            painter.setPen(QPen(color, 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            for index in range(1, self.count()):
                if active in (index - 1, index):
                    continue
                rect = self.tabRect(index)
                x = rect.left() + 0.5
                y = rect.center().y()
                painter.drawLine(QLineF(x, y - 5, x, y + 6))


class FolderTabs(QFrame):
    """QTabWidget-compatible pages whose tab bar can live elsewhere (e.g. the title bar)."""

    currentChanged = Signal(int)
    tabCloseRequested = Signal(int)

    def __init__(self, bar: QTabBar) -> None:
        super().__init__()
        self._bar = bar
        self._stack = QStackedWidget()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._layout.addWidget(self._stack)
        bar.currentChanged.connect(self._bar_changed)
        bar.tabCloseRequested.connect(self.tabCloseRequested)
        bar.tabMoved.connect(self._tab_moved)

    def embed_bar(self) -> None:
        """Show the tab bar above the pages (platforms without a title-bar host)."""
        self._layout.insertWidget(0, self._bar)

    def _bar_changed(self, index: int) -> None:
        if 0 <= index < self._stack.count():
            self._stack.setCurrentIndex(index)
        self.currentChanged.emit(index)

    def _tab_moved(self, source: int, target: int) -> None:
        widget = self._stack.widget(source)
        self._stack.removeWidget(widget)
        self._stack.insertWidget(target, widget)
        self._stack.setCurrentIndex(self._bar.currentIndex())

    def tabBar(self) -> QTabBar:
        return self._bar

    def setMovable(self, movable: bool) -> None:
        self._bar.setMovable(movable)

    def setDocumentMode(self, _enabled: bool) -> None:
        pass

    def cornerWidget(self, _corner=None):
        return None

    def addTab(self, widget, label: str) -> int:
        self._stack.addWidget(widget)
        return self._bar.addTab(label)

    def removeTab(self, index: int) -> None:
        # Drop the page first so the bar's follow-up currentChanged sees a consistent stack.
        self._stack.removeWidget(self._stack.widget(index))
        self._bar.removeTab(index)

    def count(self) -> int:
        return self._stack.count()

    def widget(self, index: int):
        return self._stack.widget(index)

    def indexOf(self, widget) -> int:
        return self._stack.indexOf(widget)

    def currentIndex(self) -> int:
        return self._bar.currentIndex()

    def currentWidget(self):
        return self._stack.widget(self._bar.currentIndex()) if self._bar.currentIndex() >= 0 else None

    def setCurrentIndex(self, index: int) -> None:
        self._bar.setCurrentIndex(index)

    def setCurrentWidget(self, widget) -> None:
        self._bar.setCurrentIndex(self._stack.indexOf(widget))

    def tabText(self, index: int) -> str:
        return self._bar.tabText(index)

    def setTabText(self, index: int, text: str) -> None:
        self._bar.setTabText(index, text)

    def setTabToolTip(self, index: int, text: str) -> None:
        self._bar.setTabToolTip(index, text)


class SettingsToolBar(QToolBar):
    """Keep control spacing and margins stable when Qt reapplies style metrics."""

    vertical_padding = SettingsButton.PADDING

    def event(self, event) -> bool:
        handled = super().event(event)
        if event.type() in (
            QEvent.Type.Polish,
            QEvent.Type.Show,
            QEvent.Type.StyleChange,
        ):
            layout = self.layout()
            if layout is not None:
                layout.setSpacing(SettingsButton.SPACING)
                padding = SettingsButton.PADDING
                layout.setContentsMargins(padding, self.vertical_padding, padding, self.vertical_padding)
        return handled
