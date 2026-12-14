# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Export README icons using the application's actual toolbar painter."""

from pathlib import Path

from PySide6.QtGui import QColor, QPalette, QPixmap
from PySide6.QtWidgets import QApplication

from rgpdf.app import apply_application_theme
from rgpdf.buttons import SettingsButton


def main() -> None:
    app = QApplication([])
    root = Path(__file__).resolve().parents[1] / "docs" / "toolbar"
    kinds = (
        "recursive", "scope_pdf", "scope_word", "scope_all", "case", "whole_word", "regex", "line_wrap",
        "highlighter", "cache", "export_pdf", "export_pdf_disabled", "language_system", "language_zh", "language_en",
        "theme_system", "sun", "moon", "about", "context_menu", "more",
        "browse", "add_folder", "search", "cancel", "help", "custom_color",
        "previous_page", "next_page", "zoom_out", "zoom_in", "fit_width", "fit_page", "trim_box", "select_text", "copy_page",
        "converter_auto", "converter_builtin", "converter_quality", "converter_fast",
    )
    for theme in ("light", "dark"):
        apply_application_theme(app, theme)
        destination = root if theme == "light" else root / "dark"
        destination.mkdir(parents=True, exist_ok=True)
        for kind in kinds:
            button = SettingsButton("export_pdf" if kind == "export_pdf_disabled" else kind)
            button.setEnabled(kind != "export_pdf_disabled")
            button.icon_foreground = app.palette().color(QPalette.ColorRole.Text)
            if kind == "highlighter":
                button.icon_foreground = QColor("#ffe128")
            button.ensurePolished()
            pixmap = QPixmap(68, 68)
            pixmap.setDevicePixelRatio(2)
            # An opaque theme-matched tile remains legible even in viewers that
            # ignore <picture> media queries and show the fallback light image.
            pixmap.fill(app.palette().color(QPalette.ColorRole.Base))
            button.render(pixmap)
            if not pixmap.save(str(destination / f"{kind}.png")):
                raise RuntimeError(f"Could not save {theme}/{kind}")
            button.close()


if __name__ == "__main__":
    main()
