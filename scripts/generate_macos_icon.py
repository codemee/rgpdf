# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Squircle artwork from scripts/export_macos_icon.py (1024 px, Apple template).
SOURCE = PROJECT_ROOT / "src" / "rgpdf" / "assets" / "rgpdf-macos.png"
OUTPUT = PROJECT_ROOT / "build-assets" / "rgpdf.icns"
ICON_SIZES = ((16, 1), (16, 2), (32, 1), (32, 2), (128, 1), (128, 2), (256, 1), (256, 2), (512, 1), (512, 2))


def render_png(source: QImage, output: Path, logical_size: int, scale: int) -> None:
    pixels = logical_size * scale
    image = source.scaled(pixels, pixels, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    if not image.save(str(output), "PNG"):
        raise RuntimeError(f"Unable to write {output}")


def main() -> int:
    if sys.platform != "darwin":
        raise SystemExit("This icon generator must run on macOS (iconutil is required).")
    if shutil.which("iconutil") is None:
        raise SystemExit("iconutil was not found; install the macOS command-line tools.")
    source = QImage(str(SOURCE))
    if source.isNull():
        raise SystemExit(f"Unable to load icon: {SOURCE}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rgpdf-icon-") as temporary:
        iconset = Path(temporary) / "rgpdf.iconset"
        iconset.mkdir()
        for size, scale in ICON_SIZES:
            suffix = "@2x" if scale == 2 else ""
            render_png(source, iconset / f"icon_{size}x{size}{suffix}.png", size, scale)
        subprocess.run(["iconutil", "--convert", "icns", "--output", str(OUTPUT), str(iconset)], check=True)
    print(f"Generated {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
