# Third-party notices

rgPDF incorporates the following third-party software and artwork. The exact versions used
for a release are recorded in `uv.lock` and in that release's corresponding
source archive.

## PyMuPDF and MuPDF

Copyright Artifex Software, Inc. and contributors.

PyMuPDF and MuPDF are available under the GNU Affero General Public License
version 3 or a commercial license from Artifex. rgPDF uses them under the
GNU AGPLv3 option.

- Project: <https://pymupdf.readthedocs.io/>
- Source: <https://github.com/pymupdf/PyMuPDF>
- License: <https://www.gnu.org/licenses/agpl-3.0.html>

## PySide6, Shiboken6, and Qt

Copyright The Qt Company Ltd. and contributors.

rgPDF uses the open-source PySide6 distribution under the GNU Lesser General
Public License version 3 option. Qt recipients retain all rights granted by
that license, including the right to replace or relink the Qt libraries.

- Project: <https://doc.qt.io/qtforpython-6/>
- Source: <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- License: <https://www.gnu.org/licenses/lgpl-3.0.html>

## regex

Copyright 2020 Matthew Barnett. Portions are derived from Python's `re` module,
copyright 1998-2001 Secret Labs AB. Additions and alterations are licensed
under the Apache License 2.0; the derived portions retain their original
Python license terms.

- Project: <https://github.com/mrabarnett/mrab-regex>
- License: <https://github.com/mrabarnett/mrab-regex/blob/hg/LICENSE.txt>

## pywin32 (Windows builds only)

Copyright Mark Hammond and contributors.

pywin32 is distributed under the Python Software Foundation License and other
permissive component licenses. rgPDF uses it to request PDF export from an
existing Microsoft Word installation; Microsoft Word itself is not included.

- Project: <https://github.com/mhammond/pywin32>
- License: <https://github.com/mhammond/pywin32/blob/main/win32/License.txt>

## @silurus/ooxml (optional built-in Word converter)

Copyright (c) 2026 Yuki Yokotani. MIT License.

The built-in Word renderer bundles the DOCX parts of `@silurus/ooxml` in
`src/rgpdf/assets/ooxml/`. The pinned version and archive integrity are recorded
in `SNAPSHOT.json`. The distribution's license and third-party notices are kept
next to it in `LICENSE` and `THIRD_PARTY_NOTICES.md`.

- Project: <https://github.com/yukiyokotani/office-open-xml-viewer>
- License: <https://opensource.org/license/mit>

## pywebview (optional `builtin-word` extra)

Copyright (c) 2014-2017, Roman Sirokov. BSD 3-Clause License. It is an optional
dependency for Python installs, and it is bundled in the Windows and macOS binaries
together with its dependencies (pythonnet, clr_loader, cffi, pycparser, bottle,
proxy_tools, typing_extensions on Windows; the pyobjc packages on macOS). The licence
files of these packages are in the `licenses/` folder of the bundle.

- Project: <https://pywebview.flowrl.com/>
- Source: <https://github.com/r0x0r/pywebview>
- License: <https://opensource.org/license/bsd-3-clause>

## Release source availability

Binary distributors must provide the complete corresponding source for the
exact release, including build scripts and the applicable third-party source
and license materials. See `docs/RELEASING.zh-TW.md`.

## Adobe Acrobat artwork

The PDF file-type control uses Adobe Inc.'s Acrobat logo from:
<https://commons.wikimedia.org/wiki/File:Adobe_Acrobat_DC_logo_2020.svg>

The source identifies the artwork as PD-textlogo (simple geometric artwork
below the copyright threshold). Adobe and Acrobat trademarks belong to Adobe
Inc. The logo identifies PDF documents; rgPDF is not affiliated with Adobe.
The SVG is packaged at `src/rgpdf/assets/acrobat.svg`.
