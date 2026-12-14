# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""PyInstaller pieces shared by rgpdf.spec and rgpdf-macos.spec for the built-in Word converter.

The converter needs the vendored renderer assets, pywebview (an optional dependency, extra
``builtin-word``) and the licence texts of everything it pulls into the bundle. Building without the
extra would silently ship a program without the feature, so that is an error here.
"""
from __future__ import annotations

import importlib.metadata
import importlib.util
import sys
from pathlib import Path

# Distributions whose licence files must travel with the binary (BSD/MIT require the notice).
LICENSED_DISTRIBUTIONS = (
    "pywebview", "pythonnet", "clr_loader", "cffi", "pycparser", "bottle", "proxy_tools", "typing_extensions",
)
# pywebview picks its GUI backend with import_module() at run time, so name the one this platform uses and
# keep the others (GTK, Qt, Android, CEF) out of the bundle.
BACKENDS = {
    "win32": ["webview.platforms.winforms", "webview.platforms.edgechromium"],
    "darwin": ["webview.platforms.cocoa", "AppKit", "Foundation", "WebKit", "UniformTypeIdentifiers",
               "Quartz", "Security", "PyObjCTools.AppHelper"],
}
UNUSED_BACKENDS = ["webview.platforms.gtk", "webview.platforms.qt", "webview.platforms.android",
                   "webview.platforms.cef"]


def _license_files(name: str):
    try:
        distribution = importlib.metadata.distribution(name)
    except importlib.metadata.PackageNotFoundError:
        return
    for file in distribution.files or ():
        parts = {part.lower() for part in file.parts}
        stem = file.name.upper()
        if "licenses" in parts or stem.startswith(("LICENSE", "COPYING", "NOTICE")):
            located = Path(distribution.locate_file(file))
            if located.is_file():
                yield located


def builtin_word_bundle(project_root: Path):
    """Return (datas, hiddenimports, excludes) that add the built-in Word converter to a bundle."""
    if importlib.util.find_spec("webview") is None:
        raise SystemExit(
            "The built-in Word converter needs pywebview. Install it before building: "
            "uv sync --extra builtin-word"
        )
    assets = project_root / "src" / "rgpdf" / "assets" / "ooxml"
    for required in ("converter.html", "direct_preview.html", "dist/docx.mjs", "dist/docx_parser_bg.wasm"):
        if not (assets / required).is_file():
            raise SystemExit(
                f"Missing renderer asset: {assets / required} "
                "(is src/rgpdf/assets/ooxml/dist/ committed? .gitignore must not exclude it)"
            )
    datas = [(str(assets), "rgpdf/assets/ooxml")]
    pyobjc = [d.metadata["Name"] for d in importlib.metadata.distributions()
              if (d.metadata["Name"] or "").lower().startswith("pyobjc")] if sys.platform == "darwin" else []
    for name in (*LICENSED_DISTRIBUTIONS, *pyobjc):
        datas.extend((str(path), f"licenses/{name}") for path in _license_files(name))
    return datas, list(BACKENDS.get(sys.platform, [])), list(UNUSED_BACKENDS)
