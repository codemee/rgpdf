import sys
from pathlib import Path
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QMessageBox
import pymupdf as fitz
import pytest
from types import SimpleNamespace

from rgpdf.main_window import MainWindow
from rgpdf.models import DocumentMatch, TextMatch


@pytest.fixture
def window(qtbot, tmp_path):
    settings = QSettings(str(tmp_path / 'shortcuts.ini'), QSettings.Format.IniFormat)
    window = MainWindow(lambda _: None, settings)
    qtbot.addWidget(window)
    window.resize(1100, 740)
    window.show()
    window.activateWindow()
    qtbot.waitUntil(window.isVisible)
    if sys.platform != 'darwin':  # Headless macOS runners never activate windows.
        qtbot.waitUntil(window.isActiveWindow)
    qtbot.wait(150)  # Finish initial native show/resize notifications.
    yield window
    window.close()
    qtbot.waitUntil(lambda: not window.isVisible())
    qtbot.wait(150)


def test_f3_crosses_documents_wraps_and_uses_active_tab(window, qtbot, tmp_path, monkeypatch):
    first = window.current_tab
    window.open_folder(tmp_path)
    other = tmp_path / 'other'
    other.mkdir()
    second = window.open_folder(other)
    monkeypatch.setattr(first.preview, 'show_match', lambda *_: None)
    monkeypatch.setattr(second.preview, 'show_match', lambda *_: None)
    match = TextMatch('x', 'x', 0, 1, 0, 0, ())
    first.documents = [DocumentMatch(tmp_path / 'a.pdf', tmp_path / 'a.pdf', (match, match)),
                       DocumentMatch(tmp_path / 'empty.pdf', tmp_path / 'empty.pdf', ()),
                       DocumentMatch(tmp_path / 'b.pdf', tmp_path / 'b.pdf', (match,))]
    first._populate_files()
    # Empty results in the active tab must leave the background tab untouched.
    second.pattern_edit.setFocus()
    qtbot.keyClick(second.pattern_edit, Qt.Key.Key_F3)
    assert first.match_list.indexOfTopLevelItem(first.match_list.currentItem()) == 0
    window.tabs.setCurrentWidget(first)
    first.pattern_edit.setFocus()
    answers = []
    def question(*args):
        answers.append(args)
        return QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, 'question', question)
    for file_row, match_row in [(0, 1), (2, 0), (2, 0)]:
        qtbot.keyClick(first.pattern_edit, Qt.Key.Key_F3)
        assert first.file_list.indexOfTopLevelItem(first.file_list.currentItem()) == file_row
        assert first.match_list.indexOfTopLevelItem(first.match_list.currentItem()) == match_row
    assert len(answers) == 1
    assert answers[0][-1] == QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, 'question', lambda *_: QMessageBox.StandardButton.Yes)
    qtbot.keyClick(first.pattern_edit, Qt.Key.Key_F3)
    assert first.file_list.currentItem() is first.file_list.topLevelItem(0)
    qtbot.keyClick(first.pattern_edit, Qt.Key.Key_F3, Qt.KeyboardModifier.AltModifier)
    assert first.file_list.currentItem() is first.file_list.topLevelItem(2)
    qtbot.keyClick(first.pattern_edit, Qt.Key.Key_F3, Qt.KeyboardModifier.AltModifier)
    assert first.file_list.currentItem() is first.file_list.topLevelItem(0)
    assert first.match_list.currentItem() is first.match_list.topLevelItem(1)


def test_zoom_shortcuts_work_from_search_and_preview(window, qtbot, monkeypatch):
    preview = window.current_tab.preview
    monkeypatch.setattr(preview, '_render', lambda: None)
    ctrl = Qt.KeyboardModifier.ControlModifier
    window.pattern_edit.setFocus()
    qtbot.keyClick(window.pattern_edit, Qt.Key.Key_0, ctrl | Qt.KeyboardModifier.AltModifier)
    actual_zoom = preview.logicalDpiX() / 72
    assert preview._zoom == actual_zoom and not preview._fit_width and not preview._fit_page
    qtbot.keyClick(window.pattern_edit, Qt.Key.Key_Equal, ctrl)
    assert preview._zoom == pytest.approx(actual_zoom * 1.25)
    preview.image_label.setFocus()
    qtbot.keyClick(preview.image_label, Qt.Key.Key_Minus, ctrl)
    assert preview._zoom == pytest.approx(actual_zoom)
    qtbot.keyClick(preview.image_label, Qt.Key.Key_0, ctrl)
    assert not preview._fit_width and preview._fit_page


def open_viewer(window, qtbot, key=Qt.Key.Key_F11):
    qtbot.wait(150)  # Let the previous layer finish closing.
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    qtbot.keyClick(window.pattern_edit, key)
    qtbot.waitUntil(lambda: window._full_screen_viewer is not None)
    viewer = window._full_screen_viewer
    qtbot.waitUntil(viewer.isFullScreen)
    viewer.activateWindow()
    qtbot.waitUntil(viewer.isActiveWindow)
    return viewer


@pytest.mark.parametrize('maximized,exit_key', [(False, Qt.Key.Key_F11), (True, Qt.Key.Key_Escape)])
@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_fullscreen_layer_leaves_main_window_untouched(window, qtbot, maximized, exit_key):
    if maximized:
        window.showMaximized()
        qtbot.waitUntil(window.isMaximized)
        qtbot.wait(150)  # Let native resize/state notifications settle before F11.
    geometry = window.geometry()
    preview = window.current_tab.preview
    preview._fit_width, preview._fit_page, preview._zoom = False, False, 2.0
    viewer = open_viewer(window, qtbot)
    assert not window.isFullScreen() and window.geometry() == geometry
    assert window.tabs.isVisible() and window.statusBar().isVisible()
    assert viewer.preview._fit_page
    qtbot.keyClick(viewer.preview.image_label, exit_key)
    qtbot.waitUntil(lambda: window._full_screen_viewer is None)
    assert window.geometry() == geometry and window.isMaximized() == maximized
    assert not preview._fit_page and preview._zoom == 2.0


@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_fullscreen_match_navigation(window, qtbot, tmp_path, monkeypatch):
    tab = window.current_tab
    monkeypatch.setattr(tab.preview, 'show_match', lambda *_: None)
    match = TextMatch('x', 'x', 0, 1, 0, 0, ())
    tab.documents = [DocumentMatch(tmp_path / name, tmp_path / name, (match,))
                     for name in ('a.pdf', 'b.pdf')]
    tab._populate_files()
    viewer = open_viewer(window, qtbot)
    label = viewer.preview.image_label
    qtbot.keyClick(label, Qt.Key.Key_F3)
    assert tab.file_list.currentItem() is tab.file_list.topLevelItem(1)
    qtbot.keyClick(label, Qt.Key.Key_F3, Qt.KeyboardModifier.AltModifier)
    assert tab.file_list.currentItem() is tab.file_list.topLevelItem(0)
    calls = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *args: calls.append(args) or QMessageBox.StandardButton.No)
    qtbot.keyClick(label, Qt.Key.Key_F3, Qt.KeyboardModifier.AltModifier)
    assert calls and calls[0][0] is window
    assert window._full_screen_requested


@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_fullscreen_fits_page_and_keeps_normal_zoom(window, qtbot, tmp_path):
    path = tmp_path / 'one-inch.pdf'
    with fitz.open() as document:
        document.new_page(width=72, height=144)
        document.save(path)
    preview = window.current_tab.preview
    preview.show_match(str(path), TextMatch('x', 'x', 0, 1, 0, 0, ()))
    ctrl = Qt.KeyboardModifier.ControlModifier
    qtbot.keyClick(window.pattern_edit, Qt.Key.Key_0, ctrl | Qt.KeyboardModifier.AltModifier)
    qtbot.waitUntil(lambda: not preview._workers and preview._page_ready)
    dpi = preview.logicalDpiX()
    assert preview.image_label.pixmap().width() == pytest.approx(dpi, abs=1)
    viewer = open_viewer(window, qtbot)
    inner = viewer.preview

    def fits():
        return (not inner._workers and not inner._resize_timer.isActive() and inner._page_ready
                and inner.image_label.width() <= inner.scroll_area.viewport().width()
                and inner.image_label.height() <= inner.scroll_area.viewport().height())
    qtbot.waitUntil(fits)
    assert inner._fit_page and not inner._fit_width
    qtbot.keyClick(inner.image_label, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window._full_screen_viewer is None)
    # The normal preview was never re-rendered or resized.
    assert not preview._fit_page and not preview._fit_width
    assert preview.image_label.pixmap().width() == pytest.approx(dpi, abs=1)
    for _ in range(2):
        viewer = open_viewer(window, qtbot)
        qtbot.waitUntil(lambda: viewer.preview._page_ready)
        qtbot.keyClick(viewer.preview.image_label, Qt.Key.Key_Escape)
        qtbot.waitUntil(lambda: window._full_screen_viewer is None)


def test_cross_document_loading_feedback_rejects_stale_render(window, tmp_path):
    preview = window.current_tab.preview
    queued = []
    preview._thread_pool = SimpleNamespace(start=queued.append)
    match = TextMatch('x', 'x', 0, 1, 0, 0, ())
    for name in ('first.pdf', 'next-chapter.pdf'):
        path = tmp_path / name
        with fitz.open() as document:
            document.new_page()
            document.save(path)
        preview.show_match(str(path), match)
        assert preview.loading_overlay.isVisible()
        assert name in preview.loading_label.text()
        assert not preview._page_ready
    queued[0].run()
    assert preview.loading_overlay.isVisible()
    assert 'next-chapter.pdf' in preview.loading_label.text()
    queued[1].run()
    assert preview._page_ready
    assert not preview.loading_overlay.isVisible()


def test_cross_document_renders_only_the_destination_match(window, tmp_path, monkeypatch):
    tab = window.current_tab
    calls = []
    monkeypatch.setattr(tab.preview, '_render', lambda: calls.append((tab.preview._path, tab.preview._match)))
    matches = tuple(TextMatch(str(i), str(i), i, i + 1, 0, 0, ()) for i in range(60))
    tab.documents = [DocumentMatch(tmp_path / name, Path(name), matches) for name in ('a.pdf', 'b.pdf')]
    tab._populate_files()
    tab.match_list.setCurrentItem(tab.match_list.topLevelItem(59))
    calls.clear()
    tab.next_match()
    assert calls == [(tmp_path / 'b.pdf', matches[0])]
    calls.clear()
    tab.next_match(-1)
    assert calls == [(tmp_path / 'a.pdf', matches[59])]


def test_search_button_becomes_cancel_and_restores(window, tmp_path, monkeypatch):
    tab = window.current_tab
    window.open_folder(tmp_path)
    tab.pattern_edit.setText('needle')
    monkeypatch.setattr(tab.thread_pool, 'start', lambda *_: None)
    tab.search_button.click()
    worker = tab.worker
    assert worker is not None
    assert tab.search_button.isEnabled() and tab.search_button.icon_kind == 'cancel'
    tab.search_button.click()
    assert worker.cancel_event.is_set()
    assert not tab.search_button.isEnabled()
    tab.worker = None
    tab._set_searching(False)
    assert tab.search_button.isEnabled() and tab.search_button.icon_kind == 'search'
    assert not hasattr(tab, 'cancel_button')


def test_preview_controls_live_in_main_toolbar_and_status_bar(window):
    preview = window.current_tab.preview
    for button in (preview.select_text_button, preview.copy_page_button, preview.trim_box_button):
        assert window.settings_toolbar.isAncestorOf(button)
        assert button.isVisible()
        assert button.visibleRegion().boundingRect().contains(button.rect().center())
    for button in (preview.previous_button, preview.next_button, preview.zoom_in_button, preview.fit_page_button):
        assert window.statusBar().isAncestorOf(button)
    assert window.statusBar().isAncestorOf(preview.page_label)
    assert window.statusBar().actions() == []
    assert window.file_list.frameWidth() == window.match_list.frameWidth() == preview.scroll_area.frameWidth() == 0


def test_fit_keeps_current_image_and_skips_duplicate_render(window, qtbot, tmp_path):
    path = tmp_path / 'fit-without-flash.pdf'
    with fitz.open() as document:
        document.new_page(width=595, height=842)
        document.save(path)
    preview = window.current_tab.preview
    preview.show_match(str(path), TextMatch('x', 'x', 0, 1, 0, 0, ()))
    preview._actual_size()
    qtbot.waitUntil(lambda: preview._page_ready and not preview._workers and not preview._resize_timer.isActive())
    before = preview.image_label.pixmap().cacheKey()
    queued = []
    preview._thread_pool = SimpleNamespace(start=queued.append)
    preview._fit_entire_page()
    assert not preview.loading_overlay.isVisible()
    assert preview.image_label.pixmap().cacheKey() == before
    preview._render()
    assert len(queued) == 1
    queued[0].run()
    qtbot.wait(180)  # Scrollbar removal must not schedule another equivalent render.
    assert len(queued) == 1
    assert preview._page_ready and not preview.loading_overlay.isVisible()
    assert preview.image_label.width() <= preview.scroll_area.viewport().width()
    assert preview.image_label.height() <= preview.scroll_area.viewport().height()


@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_closing_layer_restores_zoom_changed_by_f3(window, qtbot):
    preview = window.current_tab.preview
    preview._fit_width, preview._fit_page, preview._zoom = False, False, 2.0
    viewer = open_viewer(window, qtbot)
    preview._fit_width = True  # What show_match does to the main preview on F3.
    qtbot.keyClick(viewer.preview.image_label, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window._full_screen_viewer is None)
    assert preview.view_state() == (False, False, 2.0)


@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_fullscreen_results_panel_moves_panes_and_returns_them(window, qtbot):
    tab = window.current_tab
    viewer = open_viewer(window, qtbot)
    panel = viewer.results_panel
    qtbot.waitUntil(panel.isVisible)
    assert tab.result_splitter.window() is panel
    assert tab.file_list.isVisible() and tab.match_list.isVisible()
    qtbot.keyClick(viewer.preview.image_label, Qt.Key.Key_F9)
    assert not panel.isVisible()
    qtbot.keyClick(viewer.preview.image_label, Qt.Key.Key_F9)
    assert panel.isVisible()
    qtbot.keyClick(viewer.preview.image_label, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window._full_screen_viewer is None)
    assert tab.result_splitter.parentWidget() is tab.left_panel
    assert tab.left_panel.layout().indexOf(tab.result_splitter) == 1
    assert tab.result_splitter.isVisible()


@pytest.mark.skipif(sys.platform == 'darwin', reason='Headless macOS runners cannot activate windows or report stable DPI.')
def test_fullscreen_tools_bar_hosts_preview_tools_and_toggles(window, qtbot):
    viewer = open_viewer(window, qtbot)
    bar = viewer.tools_bar
    qtbot.waitUntil(bar.isVisible)
    preview = viewer.preview
    for widget in (preview.select_text_button, preview.copy_page_button, preview.trim_box_button,
                   preview.previous_button, preview.next_button, preview.page_label):
        assert bar.isAncestorOf(widget)
    viewer.toggle_tools()  # F8 is bound to this; key delivery depends on test-window focus.
    assert not bar.isVisible()
    viewer.toggle_tools()
    assert bar.isVisible()
    viewer.set_highlight_color('#7dddf2')
    assert window.highlight_color.name() == '#7dddf2' and preview._highlight_color == '#7dddf2'
    qtbot.keyClick(preview.image_label, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window._full_screen_viewer is None)
    assert not bar.isVisible()
