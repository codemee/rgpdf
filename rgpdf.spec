# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)


project_root = Path(SPEC).resolve().parent
sys.path.insert(0, str(project_root / "scripts"))
from pyi_builtin_word import builtin_word_bundle  # noqa: E402

word_datas, word_imports, word_excludes = builtin_word_bundle(project_root)
version_namespace = {}
exec(
    (project_root / "src" / "rgpdf" / "__init__.py").read_text(encoding="utf-8"),
    version_namespace,
)
version = version_namespace["__version__"]
version_parts = tuple(int(part) for part in version.split("."))
file_version = (*version_parts, 0)[:4]

version_info = VSVersionInfo(
    ffi=FixedFileInfo(
        filevers=file_version,
        prodvers=file_version,
        mask=0x3F,
        flags=0x0,
        OS=0x40004,
        fileType=0x1,
        subtype=0x0,
        date=(0, 0),
    ),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "040904B0",
                    [
                        StringStruct("CompanyName", "meebox"),
                        StringStruct("FileDescription", "rgPDF — Document Search"),
                        StringStruct("FileVersion", version),
                        StringStruct("InternalName", "rgpdf"),
                        StringStruct("LegalCopyright", "Copyright (C) 2026 meebox"),
                        StringStruct("OriginalFilename", "rgpdf.exe"),
                        StringStruct("ProductName", "rgPDF"),
                        StringStruct("ProductVersion", version),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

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
    excludes=[*word_excludes],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    [],
    name="rgpdf",
    exclude_binaries=True,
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
    icon=str(project_root / "build-assets" / "rgpdf.ico"),
    version=version_info,
)
bundle_files = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="rgPDF")
