# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QTabBar, QToolBar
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
