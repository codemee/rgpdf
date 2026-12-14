# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Smoke-test direct DOCX search, page rendering, and both PDF export qualities."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf as fitz

from rgpdf.direct_docx import DirectDocxRenderer
from rgpdf.models import SearchOptions
from rgpdf.ooxml_worker import ASSET_DIR
from rgpdf.search import compile_pattern
from rgpdf.word_conversion import _OoxmlConverter


def check(source, query, binary=None, *, progressive=False):
    class Direct(DirectDocxRenderer):
        def _command(self):
            return [str(binary), "--direct-docx-worker"] if binary else super()._command()

    class Exporter(_OoxmlConverter):
        def _command(self):
            return [str(binary), "--ooxml-worker"] if binary else super()._command()

    options = SearchOptions(source.parent, query)
    direct, exporter = Direct(), Exporter()
    early = []
    try:
        result = direct.search(source, options, compile_pattern(options), None, early.append if progressive else None)
        if not result.matches or (progressive and not early):
            raise RuntimeError("The expected final or provisional DOCX match did not appear.")
        match = result.matches[0]
        preview = result.native.render([match.start_page], 1.0, None)[match.start_page]
        if not preview.png.startswith(b"\x89PNG\r\n\x1a\n") or not preview.text.text or not match.highlights:
            raise RuntimeError("The DOCX preview did not provide an image, text, and highlight coordinates.")
        print(f"Direct search: {result.native.page_count} pages, {len(result.matches)} matches.")
        if early:
            print(f"Provisional preview: page {early[0].matches[0].start_page + 1}.")
    finally:
        direct.close()

    resolutions = {}
    try:
        with TemporaryDirectory(prefix="rgpdf-docx-check-") as directory:
            for quality in ("high", "fast"):
                path = Path(directory) / f"{quality}.pdf"
                exporter.convert(source, path, None, quality)
                with fitz.open(path) as pdf:
                    width, height = pdf[match.start_page].get_images()[0][2:4]
                    resolutions[quality] = width * height
                print(f"PDF {quality}: {width}×{height} px, {path.stat().st_size:,} bytes.")
    finally:
        exporter.close()
    if resolutions["high"] <= resolutions["fast"]:
        raise RuntimeError("Full quality did not produce a higher-resolution PDF image.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="Run the bundled executable instead of Python workers.")
    parser.add_argument("--source", type=Path, default=ASSET_DIR / "warm.docx")
    parser.add_argument("--query", default="Warm")
    parser.add_argument("--progressive", action="store_true", help="Also require an early matching page.")
    args = parser.parse_args()
    check(args.source.resolve(strict=True), args.query,
          args.binary.resolve(strict=True) if args.binary else None, progressive=args.progressive)


if __name__ == "__main__":
    main()
