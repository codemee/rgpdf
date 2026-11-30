# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""macOS title bar shared with the folder toolbar.

The native title bar stays (traffic lights, resize, green button) but becomes
transparent, and Qt content extends under it. An empty unifiedCompact NSToolbar
lets AppKit place the traffic lights; their frames are never moved manually.
No PyObjC dependency is needed.
"""
from __future__ import annotations

import ctypes as c
import sys

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QHBoxLayout, QToolBar, QVBoxLayout, QWidget

# NSWindowToolbarStyleUnifiedCompact, from AppKit/NSWindow.h.
_UNIFIED_COMPACT = 4
_FULL_SIZE_CONTENT_VIEW = 1 << 15
_FULLSCREEN = 1 << 14
BAR_HEIGHT = 38
LEFT_INSET = 80  # Traffic lights end near x=70; leaves a ~14 px gap before the first button.
VERTICAL_PADDING = 2  # Centers 34 px buttons in the 38 px compact title bar.


def enabled():
    return sys.platform == "darwin" and QGuiApplication.platformName() == "cocoa"


def prepare_window(window):
    """Window flags that must be set before the window is shown (Qt 6.9+)."""
    if hasattr(Qt.WindowType, "ExpandedClientAreaHint"):
        window.setWindowFlag(Qt.WindowType.ExpandedClientAreaHint)
        window.setWindowFlag(Qt.WindowType.NoTitleBarBackgroundHint)
        window.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)


class _AppKit:
    def __init__(self):
        self.lib = c.CDLL("/usr/lib/libobjc.A.dylib")
        self.lib.objc_getClass.argtypes = [c.c_char_p]
        self.lib.objc_getClass.restype = c.c_void_p
        self.lib.sel_registerName.argtypes = [c.c_char_p]
        self.lib.sel_registerName.restype = c.c_void_p
        self._calls = {}

    def send(self, receiver, selector, *args, result=c.c_void_p, types=()):
        key = (result, types)
        if key not in self._calls:
            self._calls[key] = c.CFUNCTYPE(result, c.c_void_p, c.c_void_p, *types)(("objc_msgSend", self.lib))
        return self._calls[key](receiver, self.lib.sel_registerName(selector.encode()), *args)

    def window(self, owner):
        return self.send(int(owner.winId()), "window")  # QWidget's WId is an NSView.

    def configure(self, window):
        mask = self.send(window, "styleMask", result=c.c_ulong)
        self.send(window, "setStyleMask:", mask | _FULL_SIZE_CONTENT_VIEW, result=None, types=(c.c_ulong,))
        self.send(window, "setTitlebarAppearsTransparent:", True, result=None, types=(c.c_bool,))
        self.send(window, "setTitleVisibility:", 1, result=None, types=(c.c_long,))
        toolbar = self.send(self.lib.objc_getClass(b"NSToolbar"), "new")
        try:
            self.send(toolbar, "setShowsBaselineSeparator:", False, result=None, types=(c.c_bool,))
            self.send(window, "setToolbar:", toolbar, result=None, types=(c.c_void_p,))
            self.send(window, "setToolbarStyle:", _UNIFIED_COMPACT, result=None, types=(c.c_long,))
        finally:
            self.send(toolbar, "release", result=None)

    def fullscreen(self, window):
        return bool(self.send(window, "styleMask", result=c.c_ulong) & _FULLSCREEN)


class MacTitleBar(QWidget):
    """Same interface as WindowTitleBar, backed by the native macOS title bar."""

    def __init__(self, window):
        super().__init__(window)
        self.owner = window
        self.setObjectName("windowTitleBar")
        self.setFixedHeight(BAR_HEIGHT)
        self.spacer = QWidget(self)
        self.spacer.setFixedSize(LEFT_INSET, 1)
        self.toolbar_host = QWidget(self)
        self.toolbar_layout = QVBoxLayout(self.toolbar_host)
        self.toolbar_layout.setContentsMargins(0, 0, 0, 0)
        self.toolbar_layout.setSpacing(0)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.spacer)
        layout.addWidget(self.toolbar_host, 1)
        self._press = None
        self.installEventFilter(self)
        self.api = _AppKit()
        self._native_window = None
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.sync)
        window.installEventFilter(self)

    def set_toolbar(self, toolbar):
        toolbar.setFixedHeight(BAR_HEIGHT)
        toolbar.vertical_padding = VERTICAL_PADDING
        self._apply_padding(toolbar)
        toolbar.installEventFilter(self)
        self.toolbar_layout.addWidget(toolbar)
        toolbar.show()

    @staticmethod
    def _apply_padding(toolbar):
        margins = toolbar.layout().contentsMargins()
        toolbar.layout().setContentsMargins(margins.left(), VERTICAL_PADDING, margins.right(), VERTICAL_PADDING)

    def retranslate(self):
        pass

    def toggle_maximized(self):
        self.owner.showNormal() if self.owner.isMaximized() else self.owner.showMaximized()

    def install(self):
        self.sync()
        self.timer.start()

    def drag_hit(self, point):
        if not self.rect().contains(point):
            return False
        child = self.childAt(point)
        spacer = getattr(self.owner.current_tab, "toolbar_spacer", None)
        return (child is None or child in (self.toolbar_host, self.spacer, spacer)
                or isinstance(child, QToolBar) or child.inherits("QToolBarSeparator"))

    def sync(self):
        if not self.owner.isVisible():
            return
        native = self.api.window(self.owner)
        if not native:
            return
        if native != self._native_window:
            self.api.configure(native)
            self._native_window = native
        fullscreen = self.api.fullscreen(native)
        # The empty native toolbar auto-hides in fullscreen and can cover Qt
        # controls; it is only needed to position traffic lights otherwise.
        toolbar = self.api.send(native, "toolbar")
        if toolbar and self.api.send(toolbar, "isVisible", result=c.c_bool) == fullscreen:
            self.api.send(toolbar, "setVisible:", not fullscreen, result=None, types=(c.c_bool,))
        self.spacer.setFixedWidth(0 if fullscreen else LEFT_INSET)

    def eventFilter(self, watched, event):
        if watched is self.owner:
            kind = event.type()
            if kind == QEvent.Type.Hide:
                self.timer.stop()
            elif kind == QEvent.Type.Show:
                self.install()
            elif kind in (QEvent.Type.WinIdChange, QEvent.Type.WindowStateChange):
                QTimer.singleShot(0, self.sync)
            return False
        if not isinstance(event, QEvent) or not hasattr(event, "button"):
            return False
        kind = event.type()
        point = watched.mapTo(self, event.position().toPoint()) if watched is not self else event.position().toPoint()
        if kind == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
            if self.drag_hit(point):
                self._press = None
                self.toggle_maximized()
                return True
        elif kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition().toPoint() if self.drag_hit(point) else None
        elif kind == QEvent.Type.MouseMove and self._press is not None:
            if not event.buttons() & Qt.MouseButton.LeftButton:
                self._press = None
            elif (event.globalPosition().toPoint() - self._press).manhattanLength() > QApplication.startDragDistance():
                self._press = None
                handle = self.owner.windowHandle()
                if handle is not None:
                    handle.startSystemMove()
                return True
        elif kind == QEvent.Type.MouseButtonRelease:
            self._press = None
        return False
