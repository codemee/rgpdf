# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations


TRANSLATIONS: dict[str, dict[str, str]] = {
    "zh_TW": {
        "preview_loading": "正在載入 {name}，第 {page} 頁…",
        "preview_render_failed": "無法載入此 PDF 頁面。",
        "match_navigation": "命中巡覽",
        "wrap_to_first": "已到最後一個命中，沒有下一個文件。是否跳到第一個文件的第一個命中？",
        "wrap_to_last": "已到第一個命中，沒有上一個文件。是否跳到最後一個文件的最後一個命中？",
        "window_menu": "視窗功能表",
        "window_minimize": "最小化視窗",
        "window_maximize": "最大化視窗",
        "window_restore": "還原視窗",
        "window_close": "關閉視窗",
        "context_title": "檔案管理員整合",
        "search_options": "搜尋選項",
        "context_unsupported": "檔案管理員整合僅支援 Windows 與 macOS",
        "context_open": "用 rgPDF 開啟",
        "context_install_explorer": "加入檔案總管右鍵選單",
        "context_remove_explorer": "移除檔案總管右鍵選單",
        "context_install_finder": "加入 Finder 快速動作",
        "context_remove_finder": "移除 Finder 快速動作",
        "context_installed_explorer": "已加入目前使用者的資料夾、資料夾空白處，以及 PDF／Word 檔案右鍵選單。Windows 11 可能需要先選取「顯示其他選項」。移動程式後請重新註冊。",
        "context_installed_finder": "已加入目前使用者的 Finder 快速動作。請在資料夾或 PDF／Word 檔案上按右鍵，於「快速動作／服務」選取「用 rgPDF 開啟」。若未出現，請至系統設定的鍵盤快捷鍵／服務啟用，或重新登入。移動程式後請先移除再重新加入。",
        "context_removed": "已移除 rgPDF 的檔案管理員整合。",
        'whole_word': '完整單字',
        'empty_folder_tab': '未開啟資料夾',
        'folder_missing': '資料夾不存在或無法存取，請開啟其他資料夾，或確認路徑後再試。',
        'add_folder_tab': '開啟資料夾標籤',
        'close_folder_tab': '關閉資料夾標籤',
        'close_busy_tab': '此標籤仍在搜尋或匯出。是否取消工作並關閉？',
        'tab_closing': '正在關閉',
        'tab_searching': '搜尋中',
        'tab_exporting': '匯出中',
        'background_jobs': '另有 {count} 個背景工作',
        'pending_count': '{count}（待確認）',
        'pending_page': '待確認',
        'preview_queued': '等待轉檔，前方尚有 {ahead} 份文件',
        'direct_docx_pending': '正在排版 DOCX，等待命中頁面…',
        'provisional_page': '暫定第 {page} 頁',
        'preview_converting': '正在將 Word 轉為 PDF…',
        'preview_confirming': '正在確認 PDF 命中結果…',
        'preview_failed': '無法顯示預覽：{message}',
        'initial_search_done': '初步搜尋完成，尚待確認 {count} 份文件',
        'conversion_failed': '轉檔／確認失敗',
        'clear_all_tab_cache': '清除所有資料夾共用的 Word PDF 快取？透過轉檔取得的搜尋結果將移除，直接搜尋的結果會保留。',
        'export_word': '將 Word 檔匯出為 PDF',
        'export_select': '勾選要匯出的 Word 檔（沿用主檔名篩選與子資料夾設定）',
        'export_all': '全選',
        'export_destination': '輸出資料夾',
        'export_overwrite': '覆寫輸出資料夾中既有的同名 PDF（預設略過）',
        'export_cancel': '取消',
        'export_bad_destination': '請選擇存在的輸出資料夾。',
        'export_duplicate': '所選檔案會產生同名 PDF，請取消勾選重複主檔名的檔案後再匯出。',
        'export_progress': '正在匯出 {current}/{total}：{name}',
        'export_done': '匯出完成：{exported} 份，略過 {skipped} 份，失敗 {failed} 份',
        'export_cancelled': '匯出已取消：已匯出 {exported} 份，略過 {skipped} 份，失敗 {failed} 份',
        'select_text': '選取並複製文字',
        'copy_page': '複製目前頁面為 PNG',
        'copy_selection': '複製選取文字',
        'select_all_page': '選取整頁文字',
        'no_selectable_text': '此頁沒有可選取的文字',
        'pdf_password_title': 'PDF 密碼',
        'pdf_password_prompt': '「{name}」需要密碼。\n密碼僅於本次程式工作階段保留，不會寫入檔案或設定。',
        'pdf_password_incorrect': '「{name}」的密碼不正確，請重新輸入，或略過此檔。',
        'pdf_unlock': '解鎖',
        'pdf_skip': '略過此檔',
        "app_title": "rgPDF {version} — 文件搜尋",
        "search_target": "搜尋標的",
        "drop_target_hint": "拖放一個或多個檔案／資料夾以開啟標籤；檔案使用其所在資料夾。",
        "folder": "文件資料夾",
        "stem_filter": "主檔名篩選",
        "stem_filter_hint": "例如 ch0*；留空搜尋所有主檔名",
        "stem_filter_help_title": "主檔名篩選說明",
        "stem_filter_help_content": (
            "<b>主檔名篩選（Glob）</b><br>"
            "留空時不篩選。只比對不含最後一個副檔名的完整主檔名，不比對資料夾名稱，且不區分大小寫。<br>"
            "• <code>*</code>：任意長度字串（可為空）<br>"
            "• <code>?</code>：單一字元<br>"
            "• <code>[abc]</code>：集合中的任一字元<br>"
            "• <code>[0-9]</code>：範圍中的任一字元<br>"
            "• <code>[!abc]</code>：集合以外的單一字元<br>"
            "<b>範例</b><br>"
            "• <code>ch0*</code>：符合 ch01、ch02，不符合 ch1、ch2<br>"
            "• <code>ch0?</code>：符合 ch01，不符合 ch001<br>"
            "• <code>ch0[1-3]</code>：符合 ch01、ch02、ch03<br>"
            "• <code>ch01</code>：只符合完整主檔名 ch01（例如 ch01.pdf、ch01.docx）<br>"
            "此欄位使用 Glob 語法，不受內文搜尋的規則表達式與區分大小寫設定影響。"
        ),
        "stem_filter_help": "只比對不含副檔名的主檔名，不區分大小寫。支援 *（任意字串）、?（單一字元）、[abc]、[0-9]、[!abc]。例如 ch0* 比對 ch01、ch02，不比對 ch1、ch2。留空不篩選。",
        "file_types": "搜尋檔案",
        "scope_pdf": "僅 PDF",
        "scope_word": "僅 Word（DOC、DOCX）",
        "scope_all": "PDF 與 Word",
        "browse": "瀏覽…",
        "pattern": "搜尋樣式",
        "pattern_hint": "輸入文字或正規表示式",
        "ignore_line_wraps": "忽略排版換行",
        "pattern_help": "搜尋樣式說明",
        "pattern_help_content": (
            "<b>搜尋樣式</b><br>"
            "停用規則表達式時，輸入內容會視為完整的純文字。<br>"
            "啟用時可使用例如：<br>"
            "• <code>範例\\s*\\d+</code>：『範例』、可選空白與一串數字<br>"
            "• <code>錯誤|警告</code>：符合其中任一文字<br>"
            "• <code>^\\d+-\\d+</code>：每行開頭的章節或頁碼；<code>$</code> 為行尾，預設不需 <code>(?m)</code><br>"
            "預設保留 PDF 行界與換頁；跨行可用 <code>\\s+</code> 或 <code>\\n</code>。<code>.</code> 不跨行，<code>(?s)</code> 可讓它跨行；<code>\\A</code>／<code>\\Z</code> 限定整份文件。啟用「忽略排版換行」後，已接合的行視為同一行，跨頁仍保留換行。<br>"
            "• <code>\\b[A-Z]{{2}}\\d{{4}}\\b</code>：兩個大寫字母加四位數字<br>"
            "<b>完整單字</b>預設關閉，適用於純文字與 Regex。啟用時，命中前後不可緊接字母、數字或底線等 Unicode 單字字元；例如 <code>cat</code> 不符合 <code>catalog</code> 或 <code>cat_1</code>。中文不做斷詞。<br>"
            "語法參考：<a href=\"https://github.com/mrabarnett/mrab-regex#readme\">"
            "regex 語法文件</a>"
        ),
        "plain": "純文字",
        "regex": "規則表達式",
        "case": "區分大小寫",
        "recursive": "包含子資料夾",
        "highlight_settings": "螢光筆顏色",
        "common_colors": "常用顏色",
        "custom_color": "自訂顏色…",
        "choose_highlight_color": "選擇螢光筆顏色",
        "clear_word_cache": "清除 Word 快取",
        "word_converter": "Word 處理方式",
        "converter_auto": "自動（優先使用 Word / LibreOffice；都沒有時直接搜尋 DOCX）",
        "converter_office": "僅使用 Word / LibreOffice（不用內建）",
        "converter_builtin": "內建（直接搜尋 DOCX）",
        "builtin_pdf_quality": "內建 PDF 轉換品質",
        "builtin_pdf_high": "完整品質",
        "builtin_pdf_fast": "快速（較低解析度）",
        "converter_layout_note": "使用內建引擎時，預覽版面可能與 Microsoft Word 中看到的不同。",
        "preview_converting_pages": "正在將 Word 轉為 PDF…（第 {done}/{total} 頁）",
        "preview_loading_document": "正在載入 Word 文件…",
        "preview_starting_converter": "正在啟動 Word 轉換器…",
        "converting_word_pages": "正在轉換 Word 文件：{name}（第 {done}/{total} 頁）",
        "converting_word_loading": "正在載入 Word 文件：{name}",
        "converting_word_starting": "正在啟動 Word 轉換器…",
        "clear_cache_confirm": "要刪除所有 Word 轉換產生的快取 PDF 嗎？這不會刪除原始文件。",
        "cache_cleared_body": "已刪除 {count} 個快取檔案，釋放 {size} MB。無法刪除：{failed} 個。",
        "settings": "設定",
        "about": "關於 rgPDF",
        "about_title": "關於 rgPDF",
        "about_content": (
            "<h3>rgPDF {version}</h3>"
            "<p>Copyright © 2026 meebox</p>"
            "<p>本程式依 GNU Affero General Public License version 3 授權，"
            "不附帶任何擔保。你可以依該授權使用、研究、修改及重新散布。</p>"
            "<p><a href=\"https://github.com/codemee/rgpdf/tree/v{version}\">"
            "取得本版本原始碼</a> · "
            "<a href=\"https://github.com/codemee/rgpdf/blob/v{version}/LICENSE\">"
            "完整授權條款</a> · "
            "<a href=\"https://github.com/codemee/rgpdf/blob/v{version}/THIRD-PARTY-NOTICES.md\">"
            "第三方授權</a></p>"
        ),
        "enabled": "啟用",
        "disabled": "停用",
        "search": "搜尋",
        "cancel": "取消",
        "files": "檔案",
        "matches": "命中項目",
        "filename": "檔名",
        "count": "筆數",
        "page_number": "頁碼",
        "paragraph": "段落",
        "preview": "頁面預覽",
        "ready": "選取資料夾並輸入搜尋樣式",
        "searching": "正在搜尋 {current}/{total}：{name}",
        "converting_word": "正在轉換 Word 文件：{name}",
        "preparing_search": "正在準備搜尋…",
        "screening_word": "初篩 {current}/{total}：{name}；候選 Word {candidates} 份",
        "done": "完成：搜尋 {scanned} 份文件，{files} 份有結果，共 {matches} 筆命中",
        "cancelled": "搜尋已取消：已處理 {scanned} 份文件",
        "no_results": "找不到符合項目",
        "choose_folder": "選取文件資料夾",
        "invalid": "無法搜尋",
        "warnings": "部分檔案無法搜尋",
        "warning_body": "略過 {count} 份檔案：\n\n{details}",
        "language": "語言",
        "theme": "主題",
        "system": "跟隨系統",
        "light": "淺色",
        "dark": "深色",
        "traditional_chinese": "繁體中文",
        "english": "English",
        "page": "第 {page} 頁，共 {total} 頁",
        "previous_page": "上一頁",
        "next_page": "下一頁",
        "zoom_out": "縮小",
        "zoom_in": "放大",
        "fit": "符合寬度",
        "fit_page": "符合頁面",
        "more_tools": "更多工具",
        "layout_single": "單頁（1）",
        "layout_spread": "對頁（2）",
        "layout_cover": "首頁當封面的對頁（3）",
        "trim_box": "依 TrimBox 裁切預覽（不修改原檔）",
        "page_single": "第 {start} 頁",
        "page_range": "第 {start}–{end} 頁",
        "match_count": "{count} 筆",
    },
    "en": {
        "preview_loading": "Loading {name}, page {page}…",
        "preview_render_failed": "Unable to load this PDF page.",
        "match_navigation": "Match navigation",
        "wrap_to_first": "You reached the last match with no next document. Jump to the first match in the first document?",
        "wrap_to_last": "You reached the first match with no previous document. Jump to the last match in the last document?",
        "window_menu": "Window menu",
        "window_minimize": "Minimize window",
        "window_maximize": "Maximize window",
        "window_restore": "Restore window",
        "window_close": "Close window",
        "context_title": "File manager integration",
        "search_options": "Search options",
        "context_unsupported": "File manager integration is available on Windows and macOS",
        "context_open": "Open in rgPDF",
        "context_install_explorer": "Add Explorer context menu",
        "context_remove_explorer": "Remove Explorer context menu",
        "context_install_finder": "Add Finder Quick Action",
        "context_remove_finder": "Remove Finder Quick Action",
        "context_installed_explorer": "Added folder, folder-background, PDF and Word file menus for this user. Windows 11 may show the command under Show more options. Register again after moving the app.",
        "context_installed_finder": "Added a Finder Quick Action for this user. Right-click a folder or PDF/Word file and choose Open in rgPDF under Quick Actions/Services. If absent, enable it in System Settings keyboard shortcuts / Services, or log in again. Remove and reinstall after moving the app.",
        "context_removed": "Removed rgPDF file manager integration.",
        'whole_word': 'Whole word',
        'empty_folder_tab': 'No folder open',
        'folder_missing': 'Folder is missing or inaccessible. Open another folder or check its path.',
        'add_folder_tab': 'Open folder tab',
        'close_folder_tab': 'Close folder tab',
        'close_busy_tab': 'This tab is searching or exporting. Cancel its work and close it?',
        'tab_closing': 'Closing',
        'tab_searching': 'Searching',
        'tab_exporting': 'Exporting',
        'background_jobs': '{count} other background jobs',
        'pending_count': '{count} (unconfirmed)',
        'pending_page': 'Unconfirmed',
        'preview_queued': 'Waiting for conversion; {ahead} documents ahead',
        'direct_docx_pending': 'Laying out DOCX; waiting for a matching page…',
        'provisional_page': 'Provisional page {page}',
        'preview_converting': 'Converting Word to PDF…',
        'preview_confirming': 'Confirming PDF matches…',
        'preview_failed': 'Preview unavailable: {message}',
        'initial_search_done': 'Initial search complete; {count} documents awaiting confirmation',
        'conversion_failed': 'Conversion/verification failed',
        'clear_all_tab_cache': 'Clear the shared Word PDF cache for all folders? Results from converted files will be removed. Direct search results will be retained.',
        'export_word': 'Export Word files as PDF',
        'export_select': 'Select Word files to export (using the stem filter and subfolder setting)',
        'export_all': 'Select all',
        'export_destination': 'Output folder',
        'export_overwrite': 'Overwrite existing PDFs with the same name (skip by default)',
        'export_cancel': 'Cancel',
        'export_bad_destination': 'Choose an existing output folder.',
        'export_duplicate': 'Selected files would produce duplicate PDF names. Deselect files with duplicate stems before exporting.',
        'export_progress': 'Exporting {current}/{total}: {name}',
        'export_done': 'Export complete: {exported} exported, {skipped} skipped, {failed} failed',
        'export_cancelled': 'Export cancelled: {exported} exported, {skipped} skipped, {failed} failed',
        'select_text': 'Select and copy text',
        'copy_page': 'Copy current page as PNG',
        'copy_selection': 'Copy selected text',
        'select_all_page': 'Select all page text',
        'no_selectable_text': 'This page has no selectable text',
        'pdf_password_title': 'PDF password',
        'pdf_password_prompt': 'A password is required for "{name}".\nPasswords are kept only in this application session, never in files or settings.',
        'pdf_password_incorrect': 'The password for "{name}" is incorrect. Try again or skip this file.',
        'pdf_unlock': 'Unlock',
        'pdf_skip': 'Skip file',
        "app_title": "rgPDF {version} — Document Search",
        "search_target": "Search target",
        "drop_target_hint": "Drop one or more files/folders to open tabs; files use their containing folder.",
        "folder": "Document folder",
        "stem_filter": "Filename stem filter",
        "stem_filter_hint": "e.g. ch0*; leave empty to search all stems",
        "stem_filter_help_title": "Filename stem filter help",
        "stem_filter_help_content": (
            "<b>Filename stem filter (Glob)</b><br>"
            "Leave empty for no filter. Matches the entire filename without its last extension, ignoring case; folder names are excluded.<br>"
            "• <code>*</code>: any string, including an empty string<br>"
            "• <code>?</code>: one character<br>"
            "• <code>[abc]</code>: one character from the set<br>"
            "• <code>[0-9]</code>: one character in the range<br>"
            "• <code>[!abc]</code>: one character outside the set<br>"
            "<b>Examples</b><br>"
            "• <code>ch0*</code>: matches ch01 and ch02, but not ch1 or ch2<br>"
            "• <code>ch0?</code>: matches ch01, but not ch001<br>"
            "• <code>ch0[1-3]</code>: matches ch01, ch02, and ch03<br>"
            "• <code>ch01</code>: matches only the exact stem ch01 (e.g. ch01.pdf or ch01.docx)<br>"
            "This field uses Glob syntax, independently of content search’s regular-expression and case settings."
        ),
        "stem_filter_help": "Match the filename without its extension, ignoring case. Supports * (any string), ? (one character), [abc], [0-9], and [!abc]. For example, ch0* matches ch01 and ch02, but not ch1 or ch2. Leave empty for no filter.",
        "file_types": "Search files",
        "scope_pdf": "PDF only",
        "scope_word": "Word only (DOC, DOCX)",
        "scope_all": "PDF and Word",
        "browse": "Browse…",
        "pattern": "Search pattern",
        "pattern_hint": "Enter text or a regular expression",
        "ignore_line_wraps": "Ignore layout line wraps",
        "pattern_help": "Search pattern help",
        "pattern_help_content": (
            "<b>Search pattern</b><br>"
            "With Regular Expression off, the input is matched as literal text.<br>"
            "With it on, examples include:<br>"
            "• <code>example\\s*\\d+</code>: ‘example’, optional whitespace, then digits<br>"
            "• <code>error|warning</code>: either word<br>"
            "• <code>^\\d+-\\d+</code>: chapter/page numbers at each line start; <code>$</code> is line end, without needing <code>(?m)</code><br>"
            "PDF line and page breaks are preserved by default. Use <code>\\s+</code> or <code>\\n</code> across lines. <code>.</code> does not cross lines unless <code>(?s)</code> is enabled; <code>\\A</code>/<code>\\Z</code> anchor the whole document. Ignore layout line wraps treats joined lines as one line while retaining page breaks.<br>"
            "• <code>\\b[A-Z]{{2}}\\d{{4}}\\b</code>: two uppercase letters and four digits<br>"
            "<b>Whole word</b> is off by default and applies to literal text and regex. Matches cannot touch Unicode word characters such as letters, digits, or underscores: <code>cat</code> excludes <code>catalog</code> and <code>cat_1</code>. Chinese text is not dictionary-segmented.<br>"
            "Syntax reference: <a href=\"https://github.com/mrabarnett/mrab-regex#readme\">"
            "regex documentation</a>"
        ),
        "plain": "Plain text",
        "regex": "Regular Expression",
        "case": "Case sensitive",
        "recursive": "Include subfolders",
        "highlight_settings": "Highlight color",
        "common_colors": "Common colors",
        "custom_color": "Custom color…",
        "choose_highlight_color": "Choose highlight color",
        "clear_word_cache": "Clear Word cache",
        "word_converter": "Word processing",
        "converter_auto": "Auto (prefer Word / LibreOffice; search DOCX directly when neither is installed)",
        "converter_office": "Word / LibreOffice only (never the built-in converter)",
        "converter_builtin": "Built-in (direct DOCX search)",
        "builtin_pdf_quality": "Built-in PDF conversion quality",
        "builtin_pdf_high": "Full quality",
        "builtin_pdf_fast": "Fast (lower resolution)",
        "converter_layout_note": "When the built-in renderer is used, previews may look different from the same document in Microsoft Word.",
        "preview_converting_pages": "Converting Word to PDF… (page {done}/{total})",
        "preview_loading_document": "Loading the Word document…",
        "preview_starting_converter": "Starting the Word converter…",
        "converting_word_pages": "Converting Word document: {name} (page {done}/{total})",
        "converting_word_loading": "Loading Word document: {name}",
        "converting_word_starting": "Starting the Word converter…",
        "clear_cache_confirm": "Delete every cached PDF created from Word documents? Original documents will not be deleted.",
        "cache_cleared_body": "Removed {count} cache files and freed {size} MB. Could not remove: {failed}.",
        "settings": "Settings",
        "about": "About rgPDF",
        "about_title": "About rgPDF",
        "about_content": (
            "<h3>rgPDF {version}</h3>"
            "<p>Copyright © 2026 meebox</p>"
            "<p>This program is licensed under the GNU Affero General Public License "
            "version 3 and comes with absolutely no warranty. You may use, study, "
            "modify, and redistribute it under that license.</p>"
            "<p><a href=\"https://github.com/codemee/rgpdf/tree/v{version}\">"
            "Source for this version</a> · "
            "<a href=\"https://github.com/codemee/rgpdf/blob/v{version}/LICENSE\">"
            "Full license</a> · "
            "<a href=\"https://github.com/codemee/rgpdf/blob/v{version}/THIRD-PARTY-NOTICES.md\">"
            "Third-party notices</a></p>"
        ),
        "enabled": "On",
        "disabled": "Off",
        "search": "Search",
        "cancel": "Cancel",
        "files": "Files",
        "matches": "Matches",
        "filename": "File name",
        "count": "Count",
        "page_number": "Page",
        "paragraph": "Paragraph",
        "preview": "Page preview",
        "ready": "Choose a folder and enter a search pattern",
        "searching": "Searching {current}/{total}: {name}",
        "converting_word": "Converting Word document: {name}",
        "preparing_search": "Preparing search…",
        "screening_word": "Screening {current}/{total}: {name}; Word candidates: {candidates}",
        "done": "Done: searched {scanned} documents, {files} files matched, {matches} matches",
        "cancelled": "Search cancelled after {scanned} documents",
        "no_results": "No matches found",
        "choose_folder": "Choose document folder",
        "invalid": "Cannot search",
        "warnings": "Some files could not be searched",
        "warning_body": "Skipped {count} files:\n\n{details}",
        "language": "Language",
        "theme": "Theme",
        "system": "Follow system",
        "light": "Light",
        "dark": "Dark",
        "traditional_chinese": "繁體中文",
        "english": "English",
        "page": "Page {page} of {total}",
        "previous_page": "Previous page",
        "next_page": "Next page",
        "zoom_out": "Zoom out",
        "zoom_in": "Zoom in",
        "fit": "Fit width",
        "fit_page": "Fit page",
        "more_tools": "More tools",
        "layout_single": "Single page (1)",
        "layout_spread": "Two pages (2)",
        "layout_cover": "Two pages, first page as cover (3)",
        "trim_box": "Crop preview to TrimBox (source unchanged)",
        "page_single": "Page {start}",
        "page_range": "Pages {start}–{end}",
        "match_count": "{count} matches",
    },
}


def translate(language: str, key: str, **values: object) -> str:
    catalog = TRANSLATIONS.get(language, TRANSLATIONS["en"])
    return catalog.get(key, TRANSLATIONS["en"].get(key, key)).format(**values)
