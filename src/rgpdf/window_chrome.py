# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Windows toolbar title bar, retaining native resize borders and Snap Layouts."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import math

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication, QHBoxLayout, QSizePolicy, QTabBar, QToolBar, QVBoxLayout, QWidget

ICON_SIZE = 24
ICON_PADDING = 9
BAR_HEIGHT = ICON_SIZE + ICON_PADDING * 2
CAPTION_WIDTH = 40
MIN_TABS_WIDTH = 220  # Tab strip width kept free before tool groups fold into the overflow panel.
WM_NCCALCSIZE, WM_NCHITTEST = 0x83, 0x84
WM_NCMOUSEMOVE, WM_NCMOUSELEAVE = 0xA0, 0x2A2
WM_NCLBUTTONDOWN, WM_NCLBUTTONUP = 0xA1, 0xA2
WM_MOUSEMOVE, WM_LBUTTONUP = 0x200, 0x202
HTCLIENT, HTCAPTION, HTMAXBUTTON = 1, 2, 9


def resize_hit(x, y, width, height, edge):
    """Physical client-independent coordinates, including enlarged corner grips."""
    if not (0 <= x < width and 0 <= y < height):
        return None
    left, right, top, bottom = x, width - 1 - x, y, height - 1 - y
    near = lambda a, b: (a < edge and b < edge * 2) or (a < edge * 2 and b < edge)
    for a, b, hit in ((left, top, 13), (right, top, 14), (left, bottom, 16), (right, bottom, 17)):
        if near(a, b):
            return hit
    for distance, hit in ((left, 10), (right, 11), (top, 12), (bottom, 15)):
        if distance < edge:
            return hit
    return None


class CaptionButton(QAbstractButton):
    def __init__(self, kind, window):
        super().__init__()
        self.kind, self.owner = kind, window
        self.native_hover = False
        self.setObjectName('captionButton')
        self.setFixedSize(CAPTION_WIDTH, BAR_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)

    def set_native_hover(self, hovered):
        if self.native_hover != hovered:
            self.native_hover = hovered
            self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        background = self.palette().color(QPalette.ColorRole.Window)
        foreground = self.palette().color(QPalette.ColorRole.WindowText)
        if self.underMouse() or self.native_hover or self.isDown():
            if self.kind == 'close':
                background = QColor('#c50f1f' if self.isDown() else '#e81123')
                foreground = QColor('white')
            elif background.lightness() < 128:
                background = QColor('#514459' if self.isDown() else '#3b3244')
            else:
                background = QColor('#cccccc' if self.isDown() else '#dddddd')
        painter.fillRect(self.rect(), background)
        painter.setPen(QPen(foreground, 1))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        x, y = math.floor(self.width() / 2) + .5, math.floor(self.height() / 2) + .5
        if self.kind == 'minimize':
            painter.drawLine(QPoint(int(x - 5), int(y)), QPoint(int(x + 5), int(y)))
        elif self.kind == 'maximize':
            if self.owner.isMaximized():
                painter.drawRect(QRectF(x - 3.5, y - 5.5, 7, 7))
                front = QRectF(x - 5.5, y - 3.5, 7, 7)
                painter.fillRect(front, background)
                painter.drawRect(front)
            else:
                painter.drawRect(QRectF(x - 5, y - 5, 9, 9))
        else:
            painter.drawLine(QPoint(int(x - 5), int(y - 5)), QPoint(int(x + 5), int(y + 5)))
            painter.drawLine(QPoint(int(x + 5), int(y - 5)), QPoint(int(x - 5), int(y + 5)))


class AppIconButton(QAbstractButton):
    def __init__(self, window):
        super().__init__()
        self.owner = window
        self.setObjectName('applicationIcon')
        self.setFixedSize(48, BAR_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pixmap = self.owner.windowIcon().pixmap(QSize(ICON_SIZE, ICON_SIZE), self.devicePixelRatioF())
        painter.drawPixmap(QRectF(12, ICON_PADDING, ICON_SIZE, ICON_SIZE), pixmap, QRectF(pixmap.rect()))


class WindowTitleBar(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.owner = window
        self.setObjectName('windowTitleBar')
        self.setFixedHeight(BAR_HEIGHT)
        self.icon_button = AppIconButton(window)
        self.tabs_host = QWidget()
        self.tabs_host.setObjectName('titleBarTabs')
        self.tabs_layout = QVBoxLayout(self.tabs_host)
        self.tabs_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs_layout.setSpacing(0)
        self.tabs_layout.addStretch(1)
        self.toolbar_host = QWidget()
        self.toolbar_layout = QVBoxLayout(self.toolbar_host)
        self.toolbar_layout.setContentsMargins(0, 0, 0, 0)
        self.toolbar_layout.setSpacing(0)
        self.minimize_button = CaptionButton('minimize', window)
        self.maximize_button = CaptionButton('maximize', window)
        self.close_button = CaptionButton('close', window)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.icon_button)
        layout.addWidget(self.tabs_host, 1)
        layout.addWidget(self.toolbar_host)
        for button in (self.minimize_button, self.maximize_button, self.close_button):
            layout.addWidget(button)
        self.minimize_button.clicked.connect(window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(window.close)
        self.icon_button.clicked.connect(self.show_system_menu)

    def set_tab_bar(self, bar):
        # Ignored width lets the strip shrink (and scroll) instead of pushing the tools out.
        bar.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.tabs_bar = bar
        self.tabs_layout.addWidget(bar)

    def update_tools(self):
        if not self.isVisible():  # Width is meaningless before the first show.
            return
        tab = self.owner.current_tab
        fit = getattr(tab, 'fit_tools', None)
        if fit is None:
            return
        captions = (self.minimize_button, self.maximize_button, self.close_button)
        free = self.width() - self.icon_button.width() - sum(button.width() for button in captions)
        fit(max(0, free - MIN_TABS_WIDTH))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_tools()

    def showEvent(self, event):
        super().showEvent(event)
        self.update_tools()

    def set_toolbar(self, toolbar):
        toolbar.setFixedHeight(BAR_HEIGHT)
        self.toolbar_layout.addWidget(toolbar)
        toolbar.show()

    def toggle_maximized(self):
        frame = self.owner._window_frame
        if frame.enabled:
            hwnd = int(self.owner.winId())
            command = 0xF120 if frame.api.IsZoomed(hwnd) else 0xF030
            frame.api.PostMessageW(hwnd, 0x112, command, 0)
            return
        self.owner.showNormal() if self.owner.isMaximized() else self.owner.showMaximized()

    def retranslate(self):
        for button, key in ((self.icon_button, 'window_menu'), (self.minimize_button, 'window_minimize'),
                            (self.maximize_button, 'window_restore' if self.owner.isMaximized() else 'window_maximize'),
                            (self.close_button, 'window_close')):
            button.setToolTip(self.owner.t(key))
            button.setAccessibleName(self.owner.t(key))
        self.maximize_button.update()

    def show_system_menu(self):
        self.owner._update_system_menu()
        native = self.owner._window_frame
        if not native.enabled:
            return
        point = self.icon_button.mapTo(self.owner, QPoint(0, self.icon_button.height()))
        x, y = native.screen_point(point)
        self.owner._system_menu.show(int(self.owner.winId()), x, y)

    def drag_hit(self, point):
        if not self.rect().contains(point):
            return False
        child = self.childAt(point)
        spacer = getattr(self.owner.current_tab, 'toolbar_spacer', None)
        if isinstance(child, QTabBar):
            return child.tabAt(child.mapFrom(self, point)) < 0
        return (child is None or child in (self.toolbar_host, self.tabs_host, spacer)
                or isinstance(child, QToolBar) or child.inherits('QToolBarSeparator'))


class NCCalcSizeParams(ctypes.Structure):
    _fields_ = [('rgrc', wintypes.RECT * 3), ('lppos', ctypes.c_void_p)]


class MonitorInfo(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT),
                ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]


class WindowsFrame:
    def __init__(self, window, bar):
        self.window, self.bar = window, bar
        self.enabled = QApplication.platformName() == 'windows'
        self.pressed = False
        self.hover_timer = QTimer(bar)
        self.hover_timer.setInterval(60)
        self.hover_timer.timeout.connect(self.poll_hover)
        if not self.enabled:
            return
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        signatures = {
            'DefWindowProcW': ([wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], ctypes.c_ssize_t),
            'PostMessageW': ([wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL),
            'GetWindowRect': ([wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
            'ScreenToClient': ([wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
            'ClientToScreen': ([wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
            'GetCursorPos': ([ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
            'GetDpiForWindow': ([wintypes.HWND], wintypes.UINT),
            'GetSystemMetricsForDpi': ([ctypes.c_int, wintypes.UINT], ctypes.c_int),
            'IsZoomed': ([wintypes.HWND], wintypes.BOOL),
            'MonitorFromWindow': ([wintypes.HWND, wintypes.DWORD], wintypes.HANDLE),
            'GetMonitorInfoW': ([wintypes.HANDLE, ctypes.POINTER(MonitorInfo)], wintypes.BOOL),
            'GetAsyncKeyState': ([ctypes.c_int], ctypes.c_short),
            'SetWindowPos': ([wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT], wintypes.BOOL),
        }
        for name, (args, result) in signatures.items():
            function = getattr(self.api, name)
            function.argtypes, function.restype = args, result

    def refresh_frame(self):
        if self.enabled:
            self.api.SetWindowPos(int(self.window.winId()), None, 0, 0, 0, 0, 0x37)

    def client_point(self, x, y):
        point = wintypes.POINT(x, y)
        if not self.api.ScreenToClient(int(self.window.winId()), ctypes.byref(point)):
            return QPoint(-1, -1)
        scale = self.window.devicePixelRatioF()
        return QPoint(math.floor(point.x / scale), math.floor(point.y / scale))

    def screen_point(self, point):
        scale = self.window.devicePixelRatioF()
        native = wintypes.POINT(round(point.x() * scale), round(point.y() * scale))
        self.api.ClientToScreen(int(self.window.winId()), ctypes.byref(native))
        return native.x, native.y

    def over_max(self, point):
        return self.bar.maximize_button.rect().contains(self.bar.maximize_button.mapFrom(self.window, point))

    def poll_hover(self):
        point = wintypes.POINT()
        over = bool(self.api.GetCursorPos(ctypes.byref(point))) and self.over_max(self.client_point(point.x, point.y))
        self.bar.maximize_button.set_native_hover(over)
        if self.pressed:
            if not self.api.GetAsyncKeyState(1) & 0x8000:
                self.pressed = False
            self.bar.maximize_button.setDown(self.pressed and over)
        if not over and not self.pressed:
            self.hover_timer.stop()

    def handle(self, message):
        if not self.enabled:
            return None
        msg = wintypes.MSG.from_address(int(message))
        hwnd, kind = msg.hWnd, msg.message
        if kind == WM_NCCALCSIZE:
            if not msg.wParam:
                return 0
            params = NCCalcSizeParams.from_address(msg.lParam)
            top = params.rgrc[0].top
            result = self.api.DefWindowProcW(hwnd, kind, msg.wParam, msg.lParam)
            if result:
                return result
            border = 0
            if self.api.IsZoomed(hwnd):
                dpi = self.api.GetDpiForWindow(hwnd)
                border = self.api.GetSystemMetricsForDpi(33, dpi) + self.api.GetSystemMetricsForDpi(92, dpi)
            params.rgrc[0].top = top + border
            if border:
                monitor = MonitorInfo()
                monitor.cbSize = ctypes.sizeof(monitor)
                handle = self.api.MonitorFromWindow(hwnd, 2)
                if self.api.GetMonitorInfoW(handle, ctypes.byref(monitor)):
                    rect = params.rgrc[0]
                    screen = monitor.rcMonitor
                    if (rect.left, rect.top, rect.right, rect.bottom) == (screen.left, screen.top, screen.right, screen.bottom):
                        # Without a reserved taskbar, Qt mistakes a screen-sized
                        # custom client for fullscreen and changes window styles.
                        # Keep one physical pixel of native bottom border.
                        rect.bottom -= 1
            return 0
        if kind == WM_NCHITTEST:
            x, y = ctypes.c_short(msg.lParam & 0xFFFF).value, ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
            if not self.api.IsZoomed(hwnd):
                rect = wintypes.RECT()
                if self.api.GetWindowRect(hwnd, ctypes.byref(rect)):
                    edge = round(6 * self.api.GetDpiForWindow(hwnd) / 96)
                    hit = resize_hit(x - rect.left, y - rect.top, rect.right - rect.left, rect.bottom - rect.top, edge)
                    if hit is not None:
                        return hit
            point = self.client_point(x, y)
            if self.over_max(point):
                return HTMAXBUTTON
            return HTCAPTION if self.bar.drag_hit(self.bar.mapFrom(self.window, point)) else HTCLIENT
        if kind == WM_NCMOUSEMOVE and msg.wParam == HTMAXBUTTON:
            self.bar.maximize_button.set_native_hover(True)
            self.hover_timer.start()
            return self.api.DefWindowProcW(hwnd, kind, msg.wParam, msg.lParam)
        if kind == WM_NCLBUTTONDOWN and msg.wParam == HTMAXBUTTON:
            self.pressed = True
            self.bar.maximize_button.setDown(True)
            self.hover_timer.start()
            return 0
        if kind == WM_NCLBUTTONUP and self.pressed:
            self.pressed = False
            self.bar.maximize_button.setDown(False)
            if msg.wParam == HTMAXBUTTON:
                QTimer.singleShot(0, self.bar.toggle_maximized)
            return 0
        if kind in (WM_NCMOUSELEAVE, WM_MOUSEMOVE):
            self.bar.maximize_button.set_native_hover(False)
        if kind == WM_LBUTTONUP:
            self.pressed = False
            self.bar.maximize_button.setDown(False)
        return None
