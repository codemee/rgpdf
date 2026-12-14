# Changelog

[繁體中文](CHANGELOG.zh-TW.md) · English

All notable changes are documented here. Immutable releases use `vX.Y.Z`; the moving `latest` tag points to the newest published release.

## 0.1.20 — 2026-12-14

- Shorten the wait for the first DOCX preview. The direct renderer now starts in the background shortly after the window opens, and when a search begins or the scope changes to Word or All, so the WebView boots while a folder is chosen and a query typed. It is kept for 5 minutes while unused and is never started for PDF-only scope.
- While a long DOCX is still being laid out, only newly added pages are sent for the provisional match instead of the whole document each time.
- Unconfirmed results show only "Unconfirmed" instead of a count that changes once results are confirmed.
- Add `scripts/profile_docx_first_preview.py` and the `RGPDF_DOCX_TRACE` option to time WebView startup, layout, text transfer, and the first page paint separately.

- Reuse in-memory text and page coordinates when changing the search query for unchanged DOCX files. Indexed results appear before any new previews are prepared.

- Prepare the first confirmed DOCX match page before publishing the results, then prefetch remaining matching pages as space permits. Fit views reuse cached images, and explicit zoom can show a cached image while a sharper one is produced.

- Layer folder tabs with a slight overlap and solid fills, and use a short seam to separate adjacent inactive tabs. The active tab sits in front and keeps its accent underline.

- Record the exact DOCX renderer archive and asset hashes, and check the snapshot before bundling. Maintainers can reproduce or stage a renderer update without adding Node.js to the app.

- Split Word processing from built-in PDF conversion quality in Settings. Each control has its own icons, and Fast is labeled lower resolution. Existing fast preferences carry over.
- The settings panel notes that previews from the built-in renderer may differ from the same document in Microsoft Word.

- Search DOCX directly in the main window through the system WebView. Show a highlighted page as soon as a match is available, then confirm the results after layout completes. Direct search does not create a PDF cache. Auto still prefers Word or LibreOffice when installed. Legacy Word files, PDF export, and conversion fallback retain the existing conversion path.

## 0.1.19 — 2026-12-13

- Optional built-in Word converter: `.docx` can be searched and previewed without Microsoft Word or LibreOffice (install the `builtin-word` extra). A new Word converter button in the Settings panel cycles Auto, Word/LibreOffice only, Built-in, and Built-in (fast); each keeps its own cache.
- The Windows standalone download and the macOS App now include the built-in Word converter (macOS unverified); builds fail if pywebview is missing, and the Windows smoke test converts a sample document with the packaged executable.
- Faster first built-in conversion: the converter starts when a search with Word files begins, and renderer modules load in parallel (first file waited about 6 s, now 1–2 s on a typical scan).
- Removed the ~9 s pause after the last page in full-quality conversion (page bitmaps are no longer decompressed and recompressed at save time); memory use drops accordingly.
- Conversion progress in the preview pane and status bar while a built-in conversion runs: starting the converter, loading the document, then "page x/y".
- The Word converter button uses the letters A / C / F; long descriptions in the Settings panel now wrap instead of being cut off.
- Highlights are now painted as one merged shape with outward-rounded edges, so adjacent characters no longer show 1 px seams.
- Fixed the built-in Word converter failing on every file (`ooxml-r2: TypeError: Importing a module script failed`) in a fresh checkout: the renderer modules in `src/rgpdf/assets/ooxml/dist/` were never committed because `.gitignore` excluded every `dist/` folder. The folder is now un-ignored and committed (DOCX-only subset, about 8.4 MB). Checked on macOS by converting the sample document from a source run; the packaged macOS App is still unverified.
## 0.1.18 — 2026-12-04

- macOS app icon now sits on an Apple-template squircle like system apps, and the packaged app no longer overrides its Dock icon at runtime, so the icon size no longer changes while running.

## 0.1.17 — 2026-12-03

- Fullscreen is now an overlay layer on top of the main window: the window is never resized, so entering/leaving has no flicker, F3 navigation does not flash, and the previous zoom, page and trim state are restored on exit.
- Fullscreen floating panels: a results panel (F9) that combines the file and command panes, and a tools bar (F8) with copy text/image, TrimBox, highlight color and current/total page. Both are borderless, draggable and resizable.
- Fullscreen page layouts: single page, two-page spread, and cover + spread (keys 1 / 2 / 3). Fullscreen inherits the trim, selection and highlight settings of the main window.
- Windows: the tab bar is integrated into the title bar. When the window is narrow, tool groups collapse into a `>>` panel.
- Regrouped the toolbar with native separators: Word-to-PDF export after Open Folder; highlight color grouped with TrimBox; copy text/image as its own group.
- Icons are normalized to 18 px, the folder icon is squarer, the trash icon is sharper, the export PDF icon has no arrow, and the combined PDF/Word icons overlap more cleanly.
- Tightened the margins around the workspace and status bar; silenced the PyMuPDF startup notice.
- Restored visible text-selection, page-image-copy and TrimBox controls by explicitly enabling their toolbar widget action.
- Removed same-page fit loading flashes: retain the current image, ignore duplicate render requests and calculate fit without transient scrollbars.
- Fixed slow F3 document changes: clearing old matches now blocks selection signals and renders only the destination; empty password stores skip filesystem lookups.
- Merged Search and Cancel into one button. Moved text/image copying and TrimBox to the main toolbar, zoom and page navigation to the status bar, and removed inner result/preview frames.
- Page rendering immediately shows animated loading feedback with the destination filename and page number.
- Removed the outer rounded workspace frame and flattened scrollbars.
- Added F3 / Alt+F3 forward/backward match navigation with confirmation before wrapping across document boundaries.
- Added Ctrl++/Ctrl+- zoom, Ctrl+0 fit page, and Ctrl+Alt+0 actual size with logical-DPI conversion.

## 0.1.16 — 2026-11-30

- Widened the macOS title bar's left inset to 80 px so the first toolbar button no longer crowds the green traffic light.

## 0.1.15 — 2026-11-30

- Packaged macOS App restores the PyInstaller bootloader's SDK version (26+) so traffic lights match the system size; CI prints the executable's SDK.

## 0.1.14 — 2026-11-30

- macOS now integrates the toolbar into a transparent native title bar (38 px, native traffic lights, drag and double-click maximize, fullscreen aware).
- Fixed "Follow system" language resolving to English on macOS source runs where Qt reports the C locale.

## 0.1.13 — 2026-11-30

- Pass the draft Release ID between CI jobs to avoid missing freshly created drafts in tag/list queries.
- Named the Windows ZIP's application folder `rgPDF`; the executable remains `rgpdf.exe`.
- Changed README links/images to absolute release URLs for PyPI.
- Collapsed integration, language and theme into a … Settings panel with live state labels and a selectable version footer.
- Replaced the Windows native caption with a 42 px toolbar title bar: 24 px app icon with 9 px vertical padding, full-cell caption-button hover states, native border resizing, toolbar dragging, system menu access and maximize-button Snap hit testing. Other platforms retain native captions.
- Reuse local full-test passes only for matching code/environment fingerprints; keep independent full Windows/macOS release tests.
- Cache and verify corresponding source bundles across releases, upload build outputs directly to a commit-bound draft, and publish only after all checks and assets pass. Generate bilingual release notes automatically and wait for real macOS GUI readiness.

## 0.1.11 — 2026-11-08

- Moved Open folder from the tab-bar corner to the first main-toolbar position, using the standard button size and preserving folder-tab behavior.
- Added PDF/DOC/DOCX file context menus and matching Finder Quick Action inputs, opening parent folders without changing default applications. Moved per-tab search options into Search target and stacked the file/match panes vertically, including legacy splitter-state restoration.
- Fixed folder-background context menus being hidden by an inappropriate Single selection model; registration now repairs old values and supports multiple selected folders.
- Changed Windows downloads to a complete folder ZIP, removing startup self-extraction without introducing a persistent runtime cache.
- Added early per-user instance forwarding before GUI/PDF imports or cache cleanup, including requests received during startup, existing-folder activation, minimized-window restoration, and an explicit `--new-window` override. Added native ZIP startup/IPC checks and cross-platform regression coverage.

## 0.1.10 — 2026-11-04

- Preserved PDF line/page breaks and line-ending hyphens by default, enabled multiline regex anchors so `^`/`$` match each line without `(?m)`, and limited dehyphenation to opt-in layout joining. Cross-line/page queries can use `\s+` or explicit newlines; literal spaces no longer span breaks. Updated bilingual pattern help and documentation.

## 0.1.9 — 2026-11-03

- Added opt-in per-user Explorer context menus and Finder Quick Actions, controlled by a synchronized status button immediately left of Language or install/remove CLI commands, plus folder/file startup arguments that open folder tabs without starting a search.
- Added a TrimBox preview crop toggle with crop-aware fit scaling, rotated highlights and text selection, and cropped clipboard PNG/text; source files, searches and Word PDF exports are unchanged.

## 0.1.8 — 2026-11-03

- Reduced main and preview toolbar hover/checked backgrounds to 32×32 px while retaining 34×34 px hit areas and existing spacing.
- Softened the tab/content divider, added pane focus indicators and preview keyboard paging, and made clicking the selected match return to its page after browsing elsewhere.
- Extended the rounded workspace frame around both tabs and content, removing the toolbar bottom rule and extra top spacing. Matched the toolbar background to the window and reduced the tab row to 32 px.
- Added a per-tab Whole word search toggle for literal and regex modes, shared by preliminary DOCX and authoritative PDF matching, with Unicode boundaries, persisted settings, localized help and light/dark toolbar artwork.

## 0.1.7 — 2026-11-02

- Replaced translucent disabled Word-to-PDF export marks with opaque pastel versions so overlapping logos remain solid; added light/dark disabled-icon documentation artwork.

## 0.1.6 — 2026-11-01

- Changed Word PDF export to match the combined search icon's larger overlapping marks, with Word upper-left, PDF lower-right and a 1 px arrow routed down from Word and then right into PDF.
- Sharpened help-icon rings by aligning their outer edges to device pixels while preserving thin antialiased outlines; refreshed light/dark README icons.

## 0.1.5 — 2026-10-31

- Added independent, reorderable folder tabs with multi-item drops, duplicate-path activation, per-folder settings and session restoration.
- Enabled concurrent searches and exports across tabs with one shared FIFO Word renderer, deduplicated requests, cache bypass and isolated cancellation.
- Added preliminary DOCX matches before conversion, authoritative PDF replacement and animated waiting/converting/verifying previews without blocking other searches.
- Added safe busy-tab closure, stale-event guards, per-tab progress, background-job counts and application-wide Word cache invalidation.
- Added flat, theme-aware tabs connected to a thin content frame, with continuous inactive-tab borders, selected underlines and thin close buttons that retain their target after reordering.

## 0.1.4 — 2026-10-27

- Word PDF export pairs the Word logo with a thin outward arrow within the shared 20×20 px icon footprint.
- Added selectable Word-to-PDF batch export to a chosen folder, reusing valid caches or converting into cache first, with filename collision checks, skip/overwrite handling, status-bar progress and cancellation. Disabled without eligible Word files.
- Moved About from the toolbar into the Windows title-bar system menu, with localized text; macOS uses the native application menu and other platforms retain a menu action.
- Added full-page PNG clipboard copying, including search highlights, and separators grouping preview navigation, copying, and zoom tools.
- Added one Select and copy text tool in preview, copying automatically on mouse release or page select-all, supporting CJK, multiple lines, rotated and encrypted PDFs while retaining search highlights.

## 0.1.3 — 2026-10-27

- Restored the separator before About in the right-aligned toolbar group.
- Replaced PDF text badges with the Adobe Acrobat SVG mark, sized to match Word (16 px alone, 14 px in combined mode) and partially overlapped upper-left/lower-right, with bundled assets and source attribution.
- Replaced the highlight marker glyph with a single current-color swatch and changed folder icons to equal-size overlapping monochrome outlines, clipping rear outlines beneath the front folder.

## 0.1.2 — 2026-10-27

- Added local file/folder drops to select a search folder; files use their containing folder and drops are disabled during search.
- Titled the upper-left pane Search target and moved progress/status into the full-window bottom status bar, with progress using about 40% of the width and a 240 px minimum.
- Right-aligned About, Language, and Theme in that order while keeping search tools on the left.

## 0.1.1 — 2026-10-21

- Changed checked toggle buttons to retain the hover background and removed their checked outlines.

## 0.1.0 — 2026-10-21

- Unified checked outlines and hover/pressed backgrounds at an 8 px outer corner radius from one shared constant, using a continuous 1.5 px checked outline (0.75 px inset, 7.25 px centerline radius) while retaining 1 px icon strokes.
- Fixed progress percentage contrast in dark mode by drawing light text over the track and dark text over the green fill, clipped to the actual progress.
- Added password-protected PDF search and preview with masked input, retry, per-file skip, and cancellable password waits; successful credentials remain session-only for preview navigation and zoom, without decrypted copies.

## 0.0.13 — 2026-10-20

- Draw checked-state green outlines as one antialiased closed rounded path with a 0.5 px inset, 1 px stroke, and 3.5 px centerline / 4 px outer radius, avoiding visible border seams.
- Improved dark-mode PDF badge contrast, enlarged its lettering, and prevented the Word badge from covering text in the combined file-type icon.
- Restyled the dark theme with a Unit-01-inspired deep-purple palette, neon-green selections and checked controls, and orange focus/link accents; regenerated dark documentation icons.
- Fixed multiline-mode summaries swallowing whole tables and neighboring paragraphs: honor layout separators, always bound context, and show a single-line summary of at most 160 characters while retaining complete matches and highlights.
- Added a persisted, opt-in Ignore layout line wraps icon button: join adjacent CJK wraps, preserve Latin word spaces and actual whitespace, and retain original highlight coordinates; tested paragraph, column, and cell boundaries.
- Fixed literal patterns in regex mode bypassing Word screening, ordinary images/styles forcing conversion, and scattered query characters being treated as phrase hits.
- Screen DOCX text before conversion; candidates convert independently while screening continues, and only PDF search produces official matches and page highlights.
- Reuse valid PDFs immediately; fall back for patterns with regex operators, legacy DOC, dynamic fields or unsupported content, and extraction failures.
- Remove folder-wide PDF preconversion; add screening/candidate status and stop queued work on search cancellation.

## 0.0.12 — 2026-10-19

- Moved desktop PDF extraction and matching into a reusable subprocess so CPU-heavy search cannot hold the background Word automation interpreter; retained streamed matches and cancellation cleanup.

- Began Word preparation when a folder is selected, reconciled pending work on stem/scope/recursion changes, and shared completed or in-flight conversions with search; cancelling search leaves background preparation running.

- Made Word conversion and PDF search independent: conversion continuously prepares all eligible documents, while search waits only for files not yet ready. Result order, cancellation cleanup, and concurrent stage status are preserved.

- Reused one lazily started Microsoft Word instance per conversion batch to avoid restarting Word for every uncached file; added conversion status with the current filename.

- Made Traditional Chinese the default README for GitHub and package metadata; English documentation is in README.en.md, and the duplicate Traditional Chinese README has been removed.

- Added light/dark README icon images with automatic color-scheme selection and opaque fallback tiles for Markdown viewers without picture support.

## 0.0.11 — 2026-10-16

- Reshaped the application icon into an equal-width/height silhouette with balanced margins, preserving the blue folded-document and `.*` mark.

## 0.0.10 — 2026-10-16

- Kept the toolbar height at 42 px with symmetric 4 px margins across startup and theme changes.
- Changed action icon outlines to a shared 1 px stroke and regenerated the README icons.
- Fixed Qt resetting toolbar button spacing to zero when showing the window or changing themes; actual spacing within each button group now remains 4 px.

## 0.0.9 — 2026-10-16

- Standardized action-control spacing at 4 px across the search, help, preview, toolbar, and color panels; retained compact circular color swatches.
- Aligned asymmetric toolbar glyphs by their visible vertical centers so language and theme controls line up visually with neighboring icons.
- Fixed clipped file match counts in narrow result panes by honoring content-sized numeric columns instead of forcing the final column to stretch.
- Aligned both help icons immediately to the left of their input fields. Added a help icon for the filename-stem filter, opening localized Glob syntax and examples in the same popup style as Search pattern help.
- Added a persisted filename-stem glob filter below Document folder, supporting `*`, `?`, and character classes before PDF reading or Word conversion; empty means no filter.
- Changed all application action buttons to shared vector icons, moving their labels to localized tooltips and accessible names; exported the additional icons for the README guide.
- Added a Fit page preview button that fits the whole page within the pane and adapts to resizing and page navigation, alongside Fit width.
- Changed preview arrows to browse every document page, including pages without matches, with boundary-aware button states. Use the match pane to jump between matches.
- Named the application rgPDF throughout the UI, documentation, and release display metadata; the command and Python package remain `rgpdf`.

## 0.0.8 — 2026-10-09

- Added a persisted three-state toolbar button for PDF-only, Word-only, or combined search, with distinct PDF and Word marks.
- Reordered toolbar groups so language and color theme sit immediately before About, and replaced the recursive-search glyph with nested folders.
- Added `.doc` and `.docx` search through cached PDF conversion, preferring Microsoft Word on Windows and falling back to LibreOffice.
- Word results now reuse the existing page preview, regular-expression matching, and precise highlighting pipeline without modifying source documents or running macros.
- Added startup cache expiration after 30 unused days, a 500 MB least-recently-used cap, and a toolbar action for clearing Word conversion cache.
- Added a README toolbar guide using icons exported from the application; executable builds now run only in the remote release workflow.

## 0.0.7 — 2026-08-17

- Added macOS Apple Silicon DMG download, SHA-256 verification, drag-to-install, and first-launch instructions to the installation section.

## 0.0.6 — 2026-08-17

- Changed the macOS GitHub Release download from ZIP to a DMG with an Applications shortcut.

## 0.0.5 — 2026-08-17

- Added a self-contained macOS arm64 App bundle, Retina `.icns` icon, and one-command build script.
- Added macOS App launch, bundle metadata, architecture, and ad-hoc signature verification.
- Changed releases to trigger from `vX.Y.Z` tags, testing and building Windows x86-64 and macOS arm64 in parallel.
- Automated a single GitHub Release with versioned downloads, SHA-256 files, and subsequent PyPI publication.
- Added SHA-256-verified corresponding source archives for PyMuPDF, MuPDF, PySide6, Shiboken6, and Qt.

## 0.0.4 — 2026-08-17

- Licensed rgPDF under GNU AGPLv3 and added complete third-party notices and release compliance guidance.
- Added an in-app About dialog with exact-version source and license links.
- Added reproducible PyInstaller packaging for a self-contained Windows x86-64 executable.
- Added a generated multi-resolution Windows icon, executable version metadata, and packaged-resource checks.
- Added a GitHub Actions Windows build and GUI startup smoke test.
- Added unsigned, versioned GitHub Release downloads with SHA-256 verification files.

## 0.0.3 — 2026-08-15

- Standardized toolbar icons at 20×20 px inside 34×34 px buttons with 4 px padding.
- Removed toolbar button borders, including from enabled states.
- Set consistent 4 px spacing between toolbar buttons across platforms.

## 0.0.2 — 2026-08-15

- Vertically aligned search-form labels with their input controls.
- Added interactive, localized search-pattern help with examples and a clickable regular-expression reference.
- Added the package version to the application window title.
- Added secure automated PyPI publishing through GitHub Trusted Publishing.

## 0.0.1 — 2026-08-15

- Initial public release.
- Added cross-platform multi-PDF plain-text and regular-expression search.
- Added incremental per-match results and non-blocking PDF previews.
- Added precise per-character highlights with configurable colors.
- Added English/Traditional Chinese localization and system/light/dark themes.
- Added persistent search, appearance, and window-layout settings.
