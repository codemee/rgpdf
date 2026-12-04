# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Generate the macOS app icon: artwork on its own Apple-template squircle.

macOS adds a gray backing plate to icons without their own squircle, and shows
full-bleed icons too large. The squircle occupies 824 px of the 1024 px canvas.
Run with: uv run --with pillow python scripts/export_macos_icon.py
(Pillow is only needed to regenerate the committed PNG, not to build the app.)
"""
import io
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parents[1] / "src" / "rgpdf" / "assets"
SRC = ASSETS / "rgpdf.svg"
OUT = ASSETS / "rgpdf-macos.png"
S, T, SS = 1024, 824, 4
M = (S - T) // 2


def render_artwork() -> Image.Image:
    renderer = QSvgRenderer(str(SRC))
    image = QImage(S, S, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, S, S))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    art = Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA")
    return art.crop(art.getchannel("A").getbbox())


def squircle_mask() -> Image.Image:
    n, size, points = 5.0, T * SS, []
    for i in range(720):
        t = 2 * math.pi * i / 720
        c, s = math.cos(t), math.sin(t)
        x = math.copysign(abs(c) ** (2 / n), c)
        y = math.copysign(abs(s) ** (2 / n), s)
        points.append(((x + 1) / 2 * (size - 1), (y + 1) / 2 * (size - 1)))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask.resize((T, T), Image.LANCZOS)


def main() -> None:
    art, mask = render_artwork(), squircle_mask()
    top, bottom = (250, 252, 254), (214, 224, 234)
    background = Image.new("RGBA", (T, T))
    draw = ImageDraw.Draw(background)
    for y in range(T):
        k = y / (T - 1)
        draw.line([(0, y), (T, y)], fill=tuple(round(top[i] * (1 - k) + bottom[i] * k) for i in range(3)) + (255,))
    background.putalpha(mask)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    block = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    block.putalpha(mask.point(lambda a: a * 70 // 255))
    shadow.paste(block, (M, M + 10), block)
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(14)))
    canvas.alpha_composite(background, (M, M))
    glyph = int(T * 0.62)
    ratio = glyph / max(art.size)
    art = art.resize((round(art.width * ratio), round(art.height * ratio)), Image.LANCZOS)
    canvas.alpha_composite(art, ((S - art.width) // 2, (S - art.height) // 2 + 6))
    canvas.save(OUT)
    print(f"Generated {OUT}")


if __name__ == "__main__":
    main()
