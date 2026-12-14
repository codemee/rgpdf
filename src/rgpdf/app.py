# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from rgpdf.main_window import MainWindow
from rgpdf.buttons import SettingsButton
from rgpdf.resources import application_icon
from rgpdf.word_conversion import cleanup_word_cache
from rgpdf.cli import parse_arguments


BASE_STYLE = """
QWidget { font-size: 13px; color: palette(window-text); }
QMainWindow, QWidget#centralWidget, QMenuBar, QMenu { background: palette(window); }
QFrame#folderWorkspaceFrame {
    border: 0;
    background: palette(window);
}
QFrame#folderTabs {
    border: 0;
    border-top: 1px solid palette(midlight);
    background: palette(window);
}
QTabBar#folderTabBar { background: palette(window); qproperty-drawBase: 0; }
QTabBar#folderTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 palette(midlight), stop:0.10 palette(alternate-base), stop:1 palette(alternate-base));
    color: palette(window-text);
    border: 0;
    border-bottom: 1px solid palette(midlight);
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 5px 17px 6px 12px;
    margin-right: -5px;
    min-width: 110px;
    max-width: 220px;
    min-height: 20px;
}
QTabBar#folderTabBar::tab:last { margin-right: 0; }
QTabBar#folderTabBar::tab:hover:!selected { background: palette(midlight); }
QTabBar#folderTabBar::tab:selected {
    background: palette(base);
    border-bottom: 2px solid palette(highlight);
    padding-bottom: 5px;
}
QToolBar#settingsToolbar {
    background: palette(window);
    border: 0;
    padding: 0;
    spacing: 4px;
}
QToolBar#settingsToolbar::separator {
    background: palette(mid);
    width: 1px;
    margin: 8px 2px;
}
QMenu#settingsPanelMenu {
    background: palette(base);
    border: 1px solid palette(mid);
    padding: 0;
}
QFrame#settingsPanelDivider { background: palette(midlight); border: 0; }
QLabel#settingsPanelVersion { color: palette(placeholder-text); }
QLineEdit {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 5px;
    background: palette(base);
}
QTreeWidget, QScrollArea { border: 0; border-radius: 0; padding: 0; background: palette(base); }
QToolButton {
    border: 0;
    border-radius: __TOOL_BUTTON_RADIUS__;
    background: transparent;
}
QToolBar#settingsToolbar QToolButton, QWidget#previewStatusControls QToolButton, QWidget#settingsPanel QToolButton {
    margin: 1px;
}
QToolButton:hover { background: palette(midlight); }
QToolButton:pressed { background: palette(mid); }
QToolButton:checked {
    background: palette(midlight);
    border: 0;
}
QToolButton#folderTabClose { border-radius: 4px; }
QPushButton {
    border: 0;
    border-radius: 7px;
    padding: 6px 12px;
    background: palette(button);
}
QPushButton:hover { background: palette(midlight); }
QPushButton:pressed { background: palette(midlight); }
QPushButton:disabled { color: palette(mid); }
QGroupBox {
    border: 1px solid palette(mid);
    border-radius: 7px;
    margin-top: 10px;
    padding-top: 7px;
    font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 9px; padding: 0 4px; }
QGroupBox[focusWithin="true"] { border-color: palette(highlight); }
QFrame#highlightPanel {
    background: palette(alternate-base);
    border: 1px solid palette(mid);
    border-radius: 6px;
}
QGroupBox#searchArea {
    background: palette(alternate-base);
}
QHeaderView::section {
    background: palette(alternate-base);
    color: palette(text);
    border: 0;
    border-bottom: 1px solid palette(mid);
    padding: 5px 7px;
    font-weight: 600;
}
QProgressBar { border: 0; border-radius: 3px; text-align: center; min-width: 240px; }
QProgressBar::chunk { background: palette(highlight); border-radius: 3px; }
QSplitter::handle { background: transparent; }
QStatusBar {
    background: palette(alternate-base);
    border-top: 1px solid palette(mid);
}
QStatusBar::item { border: 0; }
QStatusBar QLabel { padding: 2px 4px; }
QScrollBar:vertical {
    background: palette(alternate-base); border: 0; width: 12px; margin: 0;
}
QScrollBar:horizontal {
    background: palette(alternate-base); border: 0; height: 12px; margin: 0;
}
QScrollBar::handle:vertical {
    background: palette(placeholder-text); border: 0; border-radius: 5px;
    min-height: 24px; margin: 1px;
}
QScrollBar::handle:horizontal {
    background: palette(placeholder-text); border: 0; border-radius: 5px;
    min-width: 24px; margin: 1px;
}
QScrollBar::handle:hover { background: palette(text); }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: 0; background: transparent; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QAbstractScrollArea::corner { background: palette(alternate-base); border: 0; }
""".replace("__TOOL_BUTTON_RADIUS__", f"{SettingsButton.CORNER_RADIUS:g}px")


DARK_STYLE = """
QTabBar#folderTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 palette(midlight), stop:0.10 palette(base), stop:1 palette(base));
}
QTabBar#folderTabBar::tab:selected { background: palette(alternate-base); }
QTabBar#folderTabBar::tab:hover:!selected { background: palette(alternate-base); }
QGroupBox::title { color: #b6f53c; }
QLineEdit:focus { border: 1px solid #ffad66; }
QToolButton:pressed { background: #594078; }
QToolTip {
    background: #30223f;
    color: #eee8f7;
    border: 1px solid #755694;
    padding: 5px;
}
"""


def _light_palette(app: QApplication) -> QPalette:
    palette = app.style().standardPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f5f6f8"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#eef0f3"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#475569"))
    palette.setColor(QPalette.ColorRole.Mid, QColor("#c8ced8"))
    palette.setColor(QPalette.ColorRole.Midlight, QColor("#e2e6ed"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#718096"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#3578e5"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    return palette


def _dark_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#191320"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#eee8f7"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#21192d"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#2d203d"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#30223f"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#eee8f7"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#eee8f7"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#39274e"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#eee8f7"))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.Link, QColor("#ffad66"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#b6f53c"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#191320"))
    palette.setColor(QPalette.ColorRole.Accent, QColor("#b6f53c"))
    palette.setColor(QPalette.ColorRole.Mid, QColor("#67517d"))
    palette.setColor(QPalette.ColorRole.Midlight, QColor("#483263"))
    palette.setColor(QPalette.ColorRole.Dark, QColor("#120e19"))
    palette.setColor(QPalette.ColorRole.Shadow, QColor("#0d0911"))
    palette.setColor(QPalette.ColorRole.Light, QColor("#8264a5"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#b4a1d2"))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText, QPalette.ColorRole.PlaceholderText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor("#776888"))
    return palette


def apply_application_theme(app: QApplication, theme: str) -> None:
    selected = theme
    if theme == "system":
        scheme = app.styleHints().colorScheme()
        selected = "dark" if scheme == Qt.ColorScheme.Dark else "light"
    app.setPalette(_dark_palette() if selected == "dark" else _light_palette(app))
    # Qt caches palette() values referenced by stylesheets, so force a full repolish.
    app.setStyleSheet("")
    app.setStyleSheet(BASE_STYLE + (DARK_STYLE if selected == "dark" else ""))
    for widget in app.topLevelWidgets():
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


def open_startup_paths(window, paths) -> None:
    for value in paths:
        path = Path(value).expanduser().resolve()
        window.open_folder(path.parent if path.is_file() else path)


def main(argv=None) -> int:
    from rgpdf.bootstrap import main as start
    return start(argv)


def deliver_external_request(window, paths):
    if window._closing:
        return
    open_startup_paths(window, paths)
    if window.isMinimized():
        window.showNormal()
    else:
        window.show()
    window.raise_()
    window.activateWindow()


def run_application(arguments, *, instance=None, on_ready=None) -> int:
    cleanup_word_cache()
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("rgPDF")
    app.setApplicationDisplayName("rgPDF")
    app.setOrganizationName("rgpdf")
    # macOS: the packaged .app's Dock icon comes from its .icns, which stays the
    # same size in every state; overriding it at runtime changes its size while
    # running. Source runs use the same squircle artwork instead of Python's icon.
    if sys.platform != 'darwin':
        app.setWindowIcon(application_icon())
    elif not getattr(sys, 'frozen', False):
        app.setWindowIcon(application_icon(macos=True))
    app.setStyle("Fusion")
    app.setStyleSheet(BASE_STYLE)

    def apply_theme(theme: str) -> None:
        apply_application_theme(app, theme)

    settings = QSettings("rgpdf", "rgpdf")
    apply_theme(settings.value("appearance/theme", "system", type=str))
    window = MainWindow(apply_theme)
    open_startup_paths(window, arguments.paths)
    if instance is not None:
        window._external_instance = instance
        window._ipc_timer = QTimer(window)
        window._ipc_timer.setInterval(50)

        def receive_requests():
            for paths in instance.pending():
                deliver_external_request(window, paths)

        window._ipc_timer.timeout.connect(receive_requests)
        window._ipc_timer.start()
    app.styleHints().colorSchemeChanged.connect(
        lambda _scheme: apply_theme("system")
        if settings.value("appearance/theme", "system", type=str) == "system"
        else None
    )
    window.show()
    if on_ready is not None:
        QTimer.singleShot(0, on_ready)
    return app.exec()
