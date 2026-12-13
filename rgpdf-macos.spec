# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

import sys
from pathlib import Path

project_root = Path(SPEC).resolve().parent
sys.path.insert(0, str(project_root / "scripts"))
from pyi_builtin_word import builtin_word_bundle  # noqa: E402

word_datas, word_imports, word_excludes = builtin_word_bundle(project_root)
version_namespace = {}
exec((project_root / "src" / "rgpdf" / "__init__.py").read_text(encoding="utf-8"), version_namespace)
version = version_namespace["__version__"]

a = Analysis(
    [str(project_root / "src" / "rgpdf" / "__main__.py")],
    pathex=[str(project_root / "src")],
    binaries=[],
    datas=[
        (str(project_root / "src" / "rgpdf" / "assets" / "rgpdf.svg"), "rgpdf/assets"),
        (str(project_root / "src" / "rgpdf" / "assets" / "acrobat.svg"), "rgpdf/assets"),
        (str(project_root / "LICENSE"), "licenses"),
        (str(project_root / "THIRD-PARTY-NOTICES.md"), "licenses"),
        *word_datas,
    ],
    hiddenimports=[*word_imports],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(project_root / "scripts" / "pyi_rth_defer_qt.py")],
    # The app uses Qt, not Tk; excluding Tk makes the SDK restore below safe.
    excludes=["tkinter", *word_excludes],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="rgpdf",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
# PyInstaller rewrites the executable's SDK to Python's (uv's is 14.2/15.0),
# which makes macOS 26 draw the old small traffic lights. Restore the
# bootloader's SDK and re-sign; never claim 26 if the bootloader is older.
from PyInstaller.utils import osx as osxutils

bootloader_sdk = osxutils.get_macos_sdk_version(exe._bootloader_file("run", ""))
if bootloader_sdk >= (26, 0, 0):
    osxutils.set_macos_sdk_version(exe.name, *bootloader_sdk)
    osxutils.sign_binary(exe.name, exe.codesign_identity, exe.entitlements_file)
bundle_files = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="rgpdf")
app = BUNDLE(
    bundle_files,
    name="rgpdf.app",
    icon=str(project_root / "build-assets" / "rgpdf.icns"),
    bundle_identifier="io.github.codemee.rgpdf",
    version=version,
    info_plist={
        "CFBundleDisplayName": "rgPDF",
        "CFBundleName": "rgPDF",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "NSHighResolutionCapable": True,
        "NSRequiresAquaSystemAppearance": False,
    },
)
