import ctypes
from ctypes import wintypes
import sys

import pytest
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from rgpdf.app import apply_application_theme
from rgpdf.main_window import MainWindow
from rgpdf.window_chrome import HTCAPTION, HTCLIENT, HTMAXBUTTON, resize_hit


@pytest.mark.parametrize('point,hit', [
    ((1, 1), 13), ((598, 1), 14), ((1, 398), 16), ((598, 398), 17),
    ((1, 200), 10), ((598, 200), 11), ((300, 1), 12), ((300, 398), 15),
    ((300, 200), None), ((-1, 100), None), ((600, 100), None),
])
def test_resize_edges_corners_and_outside_coordinates(point, hit):
    assert resize_hit(*point, 600, 400, 6) == hit


@pytest.fixture
def window(qtbot, tmp_path):
    if sys.platform != 'win32':
        pytest.skip('Windows custom title bar')
    settings = QSettings(str(tmp_path / 'chrome.ini'), QSettings.Format.IniFormat)
    settings.setValue('appearance/language', 'zh_TW')
    value = MainWindow(lambda _: None, settings)
    qtbot.addWidget(value)
    value.resize(1100, 740)
    value.show()
    # Qt finishes the initial native show asynchronously; a window maximized
    # before activation settles is restored to its creation geometry (~40 ms later).
    value.activateWindow()
    qtbot.waitUntil(value.isActiveWindow, timeout=3000)
    qtbot.wait(200)
    yield value
    value.close()
    qtbot.waitUntil(lambda: not value.isVisible())


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_titlebar_alignment_full_cell_hover_and_tab_switch(window, qapp, qtbot, tmp_path, theme):
    apply_application_theme(qapp, theme)
    bar = window.title_bar
    assert bar.height() == window.settings_toolbar.height() == 42
    assert bar.icon_button.width() == 48
    assert bar.close_button.height() == 42 and bar.close_button.y() == 0
    assert bar.close_button.geometry().right() == bar.width() - 1
    assert bar.icon_button.mapTo(window, QPoint(24, 21)).y() == window.add_folder_button.mapTo(window, QPoint(17, 17)).y()
    for button in (bar.close_button, bar.minimize_button, bar.maximize_button):
        button.set_native_hover(True)
        image = button.grab().toImage()
        expected = QColor('#e81123' if button is bar.close_button else '#dddddd' if theme == 'light' else '#3b3244')
        assert image.pixelColor(2, 2) == expected
        assert image.pixelColor(image.width() - 3, image.height() - 3) == expected
        button.set_native_hover(False)
    assert bar.minimize_button.toolTip() == '最小化視窗'
    assert bar.close_button.toolTip() == '關閉視窗'
    folder = tmp_path / 'another'
    folder.mkdir()
    window.open_folder(folder)
    assert bar.toolbar_layout.count() == 1
    assert bar.toolbar_host.isAncestorOf(window.settings_toolbar)
    assert window.settings_toolbar.height() == 42
    window.tabs.setCurrentIndex(0)
    assert bar.toolbar_layout.count() == 1


def test_native_client_frame_hit_testing_and_caption_controls(window, qtbot):
    if QApplication.platformName() != 'windows':
        pytest.skip('Requires native Windows Qt platform')
    frame, bar = window._window_frame, window.title_bar
    api = frame.api
    hwnd = int(window.winId())
    api.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    api.SendMessageW.restype = ctypes.c_ssize_t
    api.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    api.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    style = api.GetWindowLongPtrW(hwnd, -16)
    assert style & 0x00C00000 and style & 0x00040000 and style & 0x00010000
    rect = wintypes.RECT()
    assert api.GetWindowRect(hwnd, ctypes.byref(rect))
    client_x, client_y = frame.screen_point(QPoint(0, 0))
    assert client_y == rect.top  # Native caption was removed.
    assert client_x > rect.left  # Native side resize border remains.

    def hit(widget, local=None):
        point = widget.mapTo(window, widget.rect().center() if local is None else local)
        x, y = frame.screen_point(point)
        return api.SendMessageW(hwnd, 0x84, 0, (x & 0xFFFF) | ((y & 0xFFFF) << 16))

    assert hit(bar.maximize_button) == HTMAXBUTTON
    assert hit(bar.minimize_button) == hit(bar.close_button) == hit(bar.icon_button) == HTCLIENT
    assert hit(window.add_folder_button) == HTCLIENT
    tabs = bar.tabs_bar
    assert hit(tabs, tabs.tabRect(0).center()) == HTCLIENT
    assert hit(tabs, QPoint(tabs.width() - 6, 10)) == HTCAPTION  # Empty tab strip drags the window.
    max_point = bar.maximize_button.mapTo(window, bar.maximize_button.rect().center())
    x, y = frame.screen_point(max_point)
    position = (x & 0xFFFF) | ((y & 0xFFFF) << 16)
    assert hit(bar.maximize_button) == HTMAXBUTTON
    # Exercise synthetic presses without depending on OS mouse capture;
    # hit testing above and the Qt caption clicks below still use the real HWND.
    message = wintypes.MSG()
    message.hWnd, message.wParam, message.lParam = hwnd, HTMAXBUTTON, position
    message.message = 0xA1
    assert frame.handle(ctypes.addressof(message)) == 0
    assert frame.pressed
    message.message = 0xA2
    assert frame.handle(ctypes.addressof(message)) == 0
    qtbot.waitUntil(window.isMaximized)
    qtbot.wait(100)
    assert window.isMaximized() and not window.isFullScreen()
    assert bar.maximize_button.toolTip() == '還原視窗'
    from win32api import GetMonitorInfo, MonitorFromWindow
    work = GetMonitorInfo(MonitorFromWindow(hwnd, 2))['Work']
    assert frame.screen_point(QPoint(0, 0)) == (work[0], work[1])
    qtbot.mouseClick(bar.maximize_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.isMaximized())
    qtbot.mouseClick(bar.minimize_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(window.isMinimized)
    window.showNormal()
    qtbot.mouseClick(bar.close_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.isVisible())


def test_application_icon_opens_existing_native_menu(window, qtbot, monkeypatch):
    if not window._window_frame.enabled:
        pytest.skip('Native menu positioning')
    calls = []
    monkeypatch.setattr(window._system_menu, 'show', lambda *args: calls.append(args))
    icon = window.title_bar.icon_button
    qtbot.mouseClick(icon, Qt.MouseButton.LeftButton)
    assert len(calls) == 1
    point = icon.mapTo(window, QPoint(0, icon.height()))
    assert calls[0] == (int(window.winId()), *window._window_frame.screen_point(point))


def test_native_press_released_outside_button_does_not_stick(window, monkeypatch):
    frame = window._window_frame
    if not frame.enabled:
        pytest.skip('Native cursor tracking')
    monkeypatch.setattr(frame.api, 'GetCursorPos', lambda point: True)
    monkeypatch.setattr(frame, 'client_point', lambda x, y: QPoint(-100, -100))
    monkeypatch.setattr(frame.api, 'GetAsyncKeyState', lambda key: 0x8000)
    frame.pressed = True
    frame.bar.maximize_button.setDown(True)
    frame.hover_timer.start()
    frame.poll_hover()
    assert frame.pressed and frame.hover_timer.isActive()
    assert not frame.bar.maximize_button.isDown()
    monkeypatch.setattr(frame.api, 'GetAsyncKeyState', lambda key: 0)
    frame.poll_hover()
    assert not frame.pressed and not frame.hover_timer.isActive()
