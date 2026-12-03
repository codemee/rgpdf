from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication
import sys

import pytest

from rgpdf.main_window import MainWindow
from rgpdf.models import SearchOptions
from rgpdf.worker import SearchWorker
from rgpdf import __version__


def _window(qtbot, tmp_path):
    settings = QSettings(str(tmp_path / 'layout.ini'), QSettings.Format.IniFormat)
    settings.setValue('appearance/language', 'en')
    window = MainWindow(lambda theme: None, settings=settings)
    qtbot.addWidget(window)
    window.resize(1100, 750)
    window.show()
    return window


def _drop(window, mime, actions=Qt.DropAction.CopyAction):
    enter = QDragEnterEvent(QPoint(40, 100), actions, mime,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window, enter)
    drop = QDropEvent(QPointF(40, 100), actions, mime,
                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window, drop)
    return enter, drop


@pytest.mark.parametrize('file', [False, True])
def test_drop_uses_folder_or_file_parent_and_persists_without_search(qtbot, tmp_path, file):
    folder = tmp_path / '文件 空白'
    folder.mkdir()
    source = folder / 'report.docx'
    source.write_bytes(b'original document')
    target = source if file else folder
    window = _window(qtbot, tmp_path)
    window.stem_filter_edit.setText('ch0*')
    window.pattern_edit.setText('needle')
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(target))])
    enter, drop = _drop(window, mime)
    assert enter.isAccepted() and drop.isAccepted()
    assert drop.dropAction() == Qt.DropAction.CopyAction
    assert window.folder_edit.text() == str(folder.resolve())
    assert window.settings.value('search/folder') == str(folder.resolve())
    assert window.worker is None and window.stem_filter_edit.text() == 'ch0*'
    assert window.pattern_edit.text() == 'needle'
    assert source.read_bytes() == b'original document'
    assert not any(field.acceptDrops() for field in (
        window.folder_edit, window.stem_filter_edit, window.pattern_edit,
    ))
    window.close()


@pytest.mark.parametrize('kind', ['remote', 'missing', 'text', 'searching', 'move'])
def test_drop_validity_and_background_search_isolation(qtbot, tmp_path, kind):
    window = _window(qtbot, tmp_path)
    window._set_folder(tmp_path)
    original = window.current_tab
    other = tmp_path / 'other'
    other.mkdir()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(other))])
    if kind == 'remote':
        mime.setUrls([QUrl('https://example.com/document.pdf')])
    elif kind == 'missing':
        mime.setUrls([QUrl.fromLocalFile(str(tmp_path / 'missing.pdf'))])
    elif kind == 'text':
        mime = QMimeData()
        mime.setText(str(other))
    elif kind == 'searching':
        window.worker = SearchWorker(SearchOptions(tmp_path, 'needle'))
    actions = Qt.DropAction.MoveAction if kind == 'move' else Qt.DropAction.CopyAction
    enter, drop = _drop(window, mime, actions)
    if kind == 'searching':
        assert enter.isAccepted() and drop.isAccepted()
        assert window.tabs.count() == 2
        assert window.current_tab is not original
        assert window.folder_edit.text() == str(other.resolve())
        assert original.folder_edit.text() == str(tmp_path)
        assert not original.worker.cancel_event.is_set()
        original.worker = None  # The test worker was deliberately never started.
    else:
        assert not enter.isAccepted() and not drop.isAccepted()
        assert window.folder_edit.text() == str(tmp_path)
    assert other.is_dir()
    window.close()


def test_multi_drop_opens_all_valid_folders(qtbot, tmp_path):
    window = _window(qtbot, tmp_path)
    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir()
    second.mkdir()
    mime = QMimeData()
    mime.setUrls([QUrl('https://example.com/a.pdf'),
                  QUrl.fromLocalFile(str(first)), QUrl.fromLocalFile(str(second))])
    enter, drop = _drop(window, mime)
    assert drop.isAccepted() and window.folder_edit.text() == str(second.resolve())
    assert [window.tabs.widget(i).folder_edit.text() for i in range(window.tabs.count())] == [str(first.resolve()), str(second.resolve())]
    window.close()


def test_target_title_statusbar_and_right_toolbar_group(qtbot, tmp_path):
    window = _window(qtbot, tmp_path)
    QApplication.processEvents()
    assert window.search_area.title() == 'Search target'
    assert window.statusBar().isAncestorOf(window.status_label)
    assert window.statusBar().isAncestorOf(window.progress_bar)
    assert not window.left_panel.isAncestorOf(window.status_label)
    assert not window.status_label.wordWrap()
    assert window.settings_toolbar.height() == (38 if window.title_bar is not None and sys.platform == 'darwin' else 42)
    if not (sys.platform == 'win32' and window.title_bar is not None):
        assert window.toolbar_spacer.width() > 100  # Windows packs the tools next to the tab strip.
    assert window.cache_button.geometry().right() < window.more_button.x()
    actions = window.settings_toolbar.actions()
    more_index = next(i for i, action in enumerate(actions)
                     if window.settings_toolbar.widgetForAction(action) is window.more_button)
    assert window.settings_toolbar.widgetForAction(actions[more_index - 1]) is window.toolbar_spacer
    for button in (window.context_menu_button, window.language_button, window.theme_button):
        assert not window.settings_toolbar.isAncestorOf(button)
        assert window.settings_panel.isAncestorOf(button)
    assert window.about_action not in actions
    assert window.settings_toolbar.width() - window.more_button.geometry().right() <= 12
    window.progress_bar.setRange(0, 100)
    window.progress_bar.setValue(75)
    window.progress_bar.show()
    QApplication.processEvents()
    assert window.progress_bar.width() >= 240
    available_status_width = window.statusBar().width() - window.preview.status_controls.width()
    assert window.progress_bar.width() >= available_status_width * 0.35
    if sys.platform != 'darwin':  # macOS CI font metrics leave the label narrower.
        assert window.status_label.width() > window.progress_bar.width()
    window._set_status('Long status ' * 100)
    assert window.status_label.toolTip() == 'Long status ' * 100
    window.resize(900, 650)
    # Native resize / DPI events may arrive after processEvents returns.
    qtbot.waitUntil(lambda: window.width() <= 900, timeout=5000)
    assert window.progress_bar.width() >= 240
    assert window.settings_toolbar.width() - window.more_button.geometry().right() <= 12
    window.language = 'zh_TW'
    window.retranslate_ui()
    assert window.search_area.title() == '搜尋標的'
    window.close()


def test_more_panel_version_live_preferences_escape_and_tab_switch(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr('rgpdf.context_menu.is_installed', lambda: False)
    window = _window(qtbot, tmp_path)
    window._set_folder(tmp_path)
    first = window.current_tab
    qtbot.mouseClick(first.more_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(first.settings_menu.isVisible)
    assert first.version_label.text() == f'rgPDF {__version__}'
    assert first.settings_panel_title.text() == 'Settings'
    qtbot.mouseClick(first.language_button, Qt.MouseButton.LeftButton)
    assert first.settings_panel_labels['language'].text() == first.language_button.toolTip()
    qtbot.mouseClick(first.theme_button, Qt.MouseButton.LeftButton)
    assert first.settings_panel_labels['theme'].text() == first.theme_button.toolTip()
    assert first.settings_menu.isVisible()
    qtbot.keyClick(first.settings_menu, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: not first.settings_menu.isVisible())
    qtbot.mouseClick(first.more_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(first.settings_menu.isVisible)
    folder = tmp_path / 'next'
    folder.mkdir()
    second = window.open_folder(folder)
    assert not first.settings_menu.isVisible()
    assert second.language_preference == first.language_preference
    assert second.theme_preference == first.theme_preference
    window.close()


def test_tool_groups_fold_into_overflow_panel_and_clones_drive_originals(qtbot, tmp_path):
    from rgpdf.buttons import SettingsButton

    window = _window(qtbot, tmp_path)
    tab = window.current_tab
    toolbar = window.settings_toolbar
    groups = len(tab.tool_groups)

    def in_toolbar(action):
        return action in toolbar.actions()

    def folded():
        return tab.visible_tool_groups

    # Width budget: the widest layout that fits wins, later groups fold first.
    assert abs(tab.tools_width(groups) - toolbar.sizeHint().width()) <= 4  # Separator metrics vary by theme.
    tab.fit_tools(tab.tools_width(groups))
    assert folded() == groups and not in_toolbar(tab.overflow_action)
    tab.fit_tools(tab.tools_width(2) + 1)
    assert folded() == 2 and in_toolbar(tab.overflow_action)
    for index, (separator, actions) in enumerate(tab.tool_groups):
        assert all(in_toolbar(a) == (index < 2) for a in actions)
    tab.fit_tools(0)
    assert folded() == 0 and not any(in_toolbar(a) for _, g in tab.tool_groups for a in g)
    assert in_toolbar(tab.overflow_action) and in_toolbar(tab._more_action)
    # Folding must not touch the buttons' own enabled state.
    assert not tab.export_word_button.isEnabled() and tab.cache_button.isEnabled()

    tab.fit_tools(tab.tools_width(1))
    tab._show_overflow()
    panel = tab.overflow_menu.actions()[0].defaultWidget()
    clones = panel.findChildren(SettingsButton)
    assert len(clones) == 4  # select, copy | trim, highlight
    assert not next(c for c in clones if c.icon_kind == 'copy_page').isEnabled()
    next(c for c in clones if c.icon_kind == 'highlighter').click()
    assert tab.highlight_button.isChecked()
    assert not tab.overflow_menu.isVisible()
    tab.fit_tools(100000)
    assert folded() == groups and not in_toolbar(tab.overflow_action)
    assert [a for a in toolbar.actions() if a in tab.tool_groups[0][1]] == tab.tool_groups[0][1]
    assert not tab.export_word_button.isEnabled() and tab.cache_button.isEnabled()
    window.close()
