# rgPDF 技術細節

繁體中文 · [English](TECHNICAL.md)

## 技術與模組邊界

rgPDF 支援 Python 3.12–3.13，並由 uv 管理。PySide6 提供桌面介面，PyMuPDF 負責 PDF 文字抽取與頁面渲染，第三方 `regex` 套件則提供 Unicode 規則表達式與單檔逾時限制。Windows 建置使用 pywin32，要求既有的 Microsoft Word 執行固定格式匯出。

| 模組 | 職責 |
| --- | --- |
| `app.py` | QApplication 生命週期、調色盤、扁平樣式與啟動流程 |
| `buttons.py` | 共用且配合主題的向量操作按鈕、中英文 tooltip 與無障礙名稱 |
| `progress.py` | 進度百分比依填滿區裁切，以不同前景色維持對比 |
| `main_window.py` | 資料夾標籤、工作階段恢復、共用轉檔／密碼與全域介面協調 |
| `folder_tab.py` | 各資料夾獨立控制項、結果、預覽與工作 |
| `folder_session.py` | FolderTabState、分頁設定與舊版預設值 |
| `main_window_toolbar.py` | 共用工具列尺寸與樣式更新 |
| `conversion_service.py` | 全視窗 FIFO 轉檔與共用需求生命週期 |
| `word_text.py` | 不含 PDF 座標的 DOCX 初步命中 |
| `busy_indicator.py` | 預覽等待狀態動畫 |
| `search.py` | 檔案探索、轉換分派、PDF 抽取、正規化、比對及座標映射 |
| `layout_text.py` | 依版面接合相鄰行，保留字元座標與儲存格邊界 |
| `word_screening.py` | 保守 DOCX 文字初篩；不確定時交由 PDF 搜尋 |
| `word_conversion.py` | Word／LibreOffice 轉換器選擇與本機 PDF 快取 |
| `word_export.py` | 背景 Word 清單與沿用快取的批次 PDF 匯出 |
| `export_dialog.py` | 匯出勾選、輸出目錄與同名檔案驗證 |
| `system_menu.py` | Windows 原生系統功能表整合 |
| `context_menu.py` | 目前使用者的檔案總管右鍵選單、Finder 快速動作建立／移除與啟動參數引號處理 |
| `worker.py` | 背景搜尋工作與跨執行緒 Qt signal |
| `pdf_search_process.py` | 可重用的 PDF 搜尋子程序、逐筆命中 IPC 與取消清理 |
| `pdf_passwords.py` | 共用 PDF 密碼驗證與以來源指紋識別的工作階段記憶體密碼 |
| `preview.py` | 非同步頁面渲染、過時請求淘汰、縮放與螢光筆 |
| `preview_text.py` | 逐字座標文字層、滑鼠選取、鍵盤／選單複製與選取標示 |
| `models.py` | 不可變搜尋選項、結果、頁面反白與抽取映射 |
| `i18n.py` | 英文與繁體中文文字目錄 |
| `resources.py` | 封裝後的應用程式圖像資源查找 |

搜尋核心不依賴 UI widget，因此可由測試或其他 Python 呼叫端獨立使用。

## Word PDF 匯出

匯出圖示沿用合併搜尋圖示的 14×14 px 標誌與 24×24 px 交疊範圍，調換為 Word 左上、Adobe PDF 右下；1 px 直角箭頭從 Word 下緣向下，經左下空白區轉向右側，指向 PDF 左緣，避免遮住標誌；箭頭隨配色變化。停用匯出圖示改用不透明的淺色填色（Word #9cafcc、PDF #f7a39c），不使用 painter opacity，使前方 PDF 在交疊處完整遮住 Word；`pdf_logo(disabled=True)` 快取重上色的 SVG 版本，啟用時標誌不變。`word_export.py` 提供背景清單與快取匯出；`export_dialog.py` 提供檔案勾選、輸出目錄及同名檢查。防抖掃描依子資料夾與主檔名 glob 設定列出 Word 檔，不受搜尋樣式與搜尋類型限制，排除 `~$` 鎖定檔，並拒絕過時的 request ID。目錄監視器更新目前根目錄與清單中 Word 檔所在目錄的變化。對話框以相對路徑提供勾選清單、輸出資料夾及預設關閉的覆寫選項，拒絕空白選取、無效輸出目錄及不區分大小寫的重複 PDF 檔名。輸出平放於指定目錄，保留原主檔名。

每個標籤內搜尋與匯出互斥，不同標籤可同時執行，轉檔則共用服務依序處理；清除快取為全視窗操作，工作期間停用。先呼叫 `cached_word_pdf`，因此即使未安裝轉檔程式，也能沿用任一渲染器的有效快取；缺少快取才透過共用指紋快取 API 與共用轉檔服務 轉檔，不做內容初篩。先在輸出目錄暫存完整 PDF，再以獨占建立方式複製；明確選擇覆寫時才取代目標。獨占建立可避免檢查後才出現的同名檔遭覆寫，也不依賴硬連結支援。複製失敗會清除未完成的輸出，收集個別錯誤並繼續其他檔案。狀態列顯示進度，可取消並保留已完成的匯出與快取；關閉視窗會取消後續作業。最後輸出資料夾儲存於 `export/folder`。

## DOCX 直接搜尋與預覽

主視窗在「內建」模式下使用相同的系統渲染器。「自動」則優先使用 Word 或 LibreOffice，兩者都未安裝時才走直接搜尋。DOCX 另有排版佇列，已就緒的 PDF 和轉檔工作仍可並行處理。每個標籤共用一個 WebView 子程序排版和按需繪頁，索引與圖片保存在記憶體中。原有預覽窗格負責繪製螢光標示和選取文字。備援轉檔、舊式 Word 檔及手動匯出仍走原本的 PDF 佇列。封裝版透過 `--direct-docx-worker` 啟動子程序，沿用既有的 PyInstaller 渲染資源與平台後端。

同一視窗的標籤共用 64 MiB 記憶體頁面快取，滿額時淘汰最久未使用的頁面。每個項目依解析後路徑、檔案大小、修改時間和頁碼識別，只保留解析度最高的 PNG 與可選取文字。螢光標示在顯示時繪製。完整命中快取時會在進入 WebView 排程前返回，即使渲染器正在排版其他文件也能使用。放大時可先顯示快取的低解析度圖片，再更新為較清晰的版本。暫定排版頁面不會用來顯示正式排版。

同一視窗也共用上限 32 MiB 的正式搜尋索引，滿額時淘汰最久未使用的項目。索引依解析後路徑、檔案大小、修改時間及換行模式識別，存放文字、逐字座標與頁面尺寸。初篩工作執行緒以目前的關鍵字直接搜尋有效索引，結果可跳過 WebView 佇列。缺少的預覽圖片會在搜尋工作送出結果之後才交由 WebView 準備。

搜尋工作會先以 1.5 倍解析度繪製第一個正式命中頁，送出該文件的搜尋結果。排版仍開啟且快取有空間時，會繼續預先繪製其餘命中頁。每頁沿用正式排版的文字座標，繪製完成後釋放渲染器，讓手動預覽優先。預先繪製失敗時仍會保留已確認的搜尋結果。適合寬度及整頁檢視可直接顯示完整的快取畫面，手動放大時可再要求較高解析度的畫面。

直接渲染器的啟動（Python 子程序、WebView2、頁面與 ooxml 模組載入）約需數秒，與文件大小無關，所以資料夾分頁會預先啟動：視窗顯示約 1 秒後、開始搜尋時，以及搜尋範圍切到 Word／全部時（僅限可見分頁，且範圍需包含 Word）。預先啟動的閒置保留時間為 5 分鐘（`PRESTART_IDLE_SECONDS`），一般工作後仍為 90 秒。排版中的暫定結果只傳送上次之後新增的頁面（含上次最後一頁，因其可能尚未排完）。

以環境變數 `RGPDF_DOCX_TRACE=1` 啟動工作程序，頁面會回報各階段計時（讀檔、載入、部分排版、文字收集、繪製）以及 worker 的啟動時間點。`uv run --extra builtin-word python scripts/profile_docx_first_preview.py [--source 檔案] [--query 關鍵字] [--prestart 秒數]` 會輸出從搜尋開始到首個預覽的時間軸；未指定檔案時會產生合成的大型 DOCX。

設定分別以 `word/converter_mode` 儲存 Word 處理方式，以 `word/builtin_pdf_quality` 儲存內建 PDF 品質。舊的 `builtin-fast` 會遷移成 `builtin` 加上快速品質。只有實際產生內建 PDF（包含「自動」的內建備援）時，品質才會影響轉換器與快取鍵。共用轉檔程序會在設定改變後，為後續工作更新轉換器。

在專案根目錄執行 `uv run --extra builtin-word python prototypes/word-preview/direct_preview.py`。獨立的 Qt 視窗透過 pywebview 子程序使用系統 WebView，Windows 為 WebView2，macOS 為 WKWebView。它可開啟一份 DOCX，使用與 rgPDF 相同的 Python regex 引擎搜尋排版後的文字，只繪製目前查看的頁面並標示命中。畫面會顯示開啟、索引、搜尋及繪製耗時。頁碼由隨附的 DOCX 引擎決定，原型對換行的判定可能與 PDF 搜尋結果不同。

排版期間可先搜尋 DOCX 文字，顯示初步命中。已排出的頁面若有命中，就能先預覽，並顯示暫定頁碼與標示。整份文件排版完成後，會以完整的結果取代初步結果。排版引擎會決定可見文字與閱讀順序，所以兩階段的命中數可能不同。

可執行 `uv run --extra builtin-word python prototypes/word-preview/probe_native_webview.py 檔案.docx 關鍵字`，用系統 WebView 驗證同一套排版和搜尋流程。請選擇前幾頁有命中的多頁文件。驗證程式會檢查頁面 PNG 和命中座標是否早於完整結果抵達，並確認未載入 Qt WebEngine。它沿用內建 Word 轉換功能已使用的套件和渲染資源。已驗證 Windows WebView2，macOS WKWebView 仍需實測。

## 內建 Word 轉換

選用的轉換器（`pip install "rgpdf[builtin-word]"`）可在沒有 Microsoft Word 或 LibreOffice 的情況下，把 `.docx` 轉成可搜尋的 PDF，搜尋、預覽與螢光標示沿用一般 PDF 管線，完全不需修改。它是 `word_conversion.available_converters()` 的第三個項目，與 `microsoft-word`、`libreoffice` 並列。

| 組成 | 職責 |
| --- | --- |
| `word_conversion.py` | 轉換模式（`auto`、`office`、`builtin`、`builtin-fast`；`set_converter_mode`）、`_OoxmlConverter`（父行程端）、快取名稱 `ooxml-r2`／`ooxml-fast-r2`（輸出改變時請提高後綴） |
| `ooxml_worker.py` | 子行程：隱藏的 pywebview 視窗、本機 HTTP 伺服器、組合 PDF |
| `assets/ooxml/` | 內附 `@silurus/ooxml` 的 DOCX 資源，由 `SNAPSHOT.json` 固定版本、壓縮檔網址、SHA-512 與各檔案的 SHA-256。`converter.html` 與 `direct_preview.html` 共用這些資源。Windows 和 macOS 封裝只收錄快照及 rgPDF 的整合檔案。 |

### 更新內附的 DOCX 渲染器

在專案根目錄執行下列命令。驗證與重建透過 uv 執行 Python；從 npm 下載時需要網路，也可用 `--archive` 提供本機壓縮檔。

1. 執行 `uv run python scripts/vendor_ooxml.py rebuild --verify` 重現目前版本。工具會核對 npm 壓縮檔的 SHA-512、重建 DOCX 資源清單，再逐檔比對雜湊。
2. 開一個獨立更新分支。讀過上游發布說明後，執行 `uv run python scripts/vendor_ooxml.py rebuild --version X.Y.Z --output .test-tmp-ooxml-next`，把指定版本預先輸出，檢查檔案數、體積、授權和資源差異。工具會追蹤常值匯入與資源網址；上游新增以程式計算的網址時，仍需人工檢查與執行驗證。
3. 在乾淨的 checkout 執行 `uv run python scripts/vendor_ooxml.py rebuild --version X.Y.Z --integrity SHA512_VALUE --apply`，使用暫存版 `SNAPSHOT.json` 的完整性雜湊。若已有本機壓縮檔，可加上 `--archive ARCHIVE.tgz`。命令會替換內附快照，保留 rgPDF 的 HTML 與範例。
4. 執行 `uv run python scripts/vendor_ooxml.py check --strict` 與完整測試，再分別在 Windows 和 macOS 執行 `uv run --extra builtin-word python scripts/check_docx_renderer.py`。若樣本在前幾頁就有命中，可加 `--source FILE.docx --query KEYWORD --progressive`。用含中日韓文字、表格、註腳的樣本比較頁碼、標示和排版時間。發布 CI 也會對封裝版執行驗證；macOS 渲染檢查在該平台完成驗證前先回報結果，不阻擋發布。
5. 若新版改變 PDF 輸出，同步更新 `OOXML_NAME` 和 `OOXML_FAST_NAME` 的尾碼，避免搜尋或匯出沿用上一版的 PDF 快取。快照與整合改動一起提交，方便回退。
| `conversion_service.py` | 記錄執行中項目的（已轉頁數、總頁數；總頁數 `-1` 表示 worker 啟動中、`0` 表示載入文件、`n` 表示逐頁算圖）；`progress()`／`running()` 供預覽區與狀態列使用 |

**行程模型。** worker 以 `python -m rgpdf.ooxml_worker` 執行（封裝版為 `rgpdf.exe --ooxml-worker`，在 `bootstrap.main` 解析參數前分派）。它從隨機的 `127.0.0.1` 埠提供資源與輸入檔，並在隱藏的系統 Web 視圖（Windows 為 WebView2）中載入。行程間用原始的 stdin／stdout 檔案描述子傳送 JSON 行（`pythonw` 下 `sys.stdout` 為 `None`）：`ready`、`begin`、`progress`、`done`、`error`。`word_conversion_session()` 讓每個轉換執行緒共用一個 `_OoxmlConverter`，所以一次搜尋只啟動一次 Web 視圖；閒置 90 秒後結束，取消、逾時或任何錯誤都會強制結束，不會在狀態不明時重用。

**PDF 版面。** 每頁為一張點陣圖（`high`：96 dpi 的 2 倍、無損；`fast`：1.25 倍 JPEG 0.82），再疊上不可見文字層（render mode 3），每個字元一個字形，字型為 PyMuPDF 內建的 `cjk`。每個字元的框就是搜尋結果的螢光範圍：高度為字級的 1.1 倍，以檢視器提供的螢光範圍置中並上移 0.07 em；寬度以文字矩陣的水平縮放調整，使字形寬度等於字元格寬；相鄰字元之間不留間隙。文字層直接寫成原始內容串流：`page.insert_text` 與逐字元 `TextWriter` 每字約 3 毫秒，分組的 `TextWriter` 會打亂串流順序、使抽出的文字行破碎，而原始串流只需微秒且抽出結果相同。

**效能發現**（Windows、73 頁、23.8 MB 文件；完整品質 191 秒 → 41 秒，快速 18 秒）：
- 隱藏視窗會被 Chromium 節流（解析文件 17 秒，不節流為 7 秒）。worker 設定 `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS`，關閉計時器節流、算圖程序背景化與遮蔽偵測。
- `canvas.toBlob` 同樣被節流（約每頁 1 秒），頁面改用同步的 `toDataURL`。
- Web 視圖到 Python 的傳輸約每頁 25 毫秒，不是瓶頸。

**點陣圖嵌入。** `high` 由 Web 視圖送出瀏覽器（`CompressionStream`）已壓縮的 RGB 像素串流，worker 直接存成 `/FlateDecode` 影像、不再處理。先前以 PNG 呼叫 `insert_image()` 會把每頁解成原始像素（73 頁約 760 MB），`save(deflate=True)` 再一次壓縮全部，造成最後一頁後約 9 秒的停頓。現在只用 `deflate_fonts` 存檔（`deflate=True` 會連已有濾鏡的串流再壓一次），並自行設定 `/Filter`（`update_stream()` 會丟掉它）。結果：停頓降為 0.1 秒，輸出與先前逐像素相同。

**啟動成本**（小文件、Windows；原本第一份文件要等約 6 秒）：

| 階段 | 耗時 | 處理方式 |
| --- | --- | --- |
| Python 與 `pymupdf`、`webview` 匯入 | 0.4 秒 | 無法縮減 |
| pythonnet／WinForms 與 WebView2 啟動到頁面可執行 | 約 2.8 秒 | 已是下限：GPU、`--disable-extensions` 等旗標與持久設定檔都沒有可量測的差異 |
| 載入約 66 個算圖模組 | 1.7 秒 → 0.75 秒 | `converter.html` 依 `docx.mjs` 的靜態匯入圖在啟動時為每個模組產生 `<link rel="modulepreload">`，讓 Chromium 並行抓取而非逐一抓取；伺服器同時啟用 HTTP/1.1 keep-alive |
| 第一次 `DocxDocument.load`（WASM 編譯、JIT） | 額外約 1.1 秒 | 頁面就緒後，趁 worker 閒置先轉換 1 KB 的 `warm.docx` |
| 後續文件 | 每份約 0.7 秒 | 解析與排版 |

剩下約 3.8 秒是「隱藏」而非消除：搜尋範圍包含 Word 時，開始搜尋就呼叫 `WordConversionService.warm_up()`，若內建轉換是首選，`word_conversion_session(warm_up=True)` 會立即啟動 worker（`_OoxmlConverter.prestart()`）。第一份文件的等待時間：未預啟動 6.1 秒，掃描 3 秒後 2.3 秒，掃描 6 秒後 1.3 秒。沒用到的 worker 仍會在閒置 90 秒後結束。`prototypes/word-preview/startup_probe.py` 可重現量測。
**預覽繪製。** `PreviewRenderWorker` 把同一頁的所有螢光矩形當成一個路徑填色，並將邊界向外取整，相鄰字元框因此不會出現 1 像素白縫，也不會重疊混色。

**限制。** 僅支援 `.docx`；文字層中上標會併入同一行（`2⁹` 抽出為 `29`）；分頁可能與 Word 不同；macOS（WKWebView）未驗證。研究紀錄、原型與剖析腳本見 `docs/rgpdf-word-preview-research.md` 與 `prototypes/word-preview/`。
## 搜尋管線

1. `discover_documents` 依 `SearchOptions.search_scope` 選定的檔案類型，以穩定的相對路徑順序列舉；是否遞迴由 `SearchOptions.recursive` 控制。`SearchOptions.stem_glob` 可使用大小寫折疊後的 `fnmatchcase` glob 語法比對完整 `Path.stem`（只移除最後一個副檔名），留空不篩選。明確傳入 `paths` 時同樣會在讀取或轉換前篩選，因此進度與已搜尋檔案數只包含符合的檔案；此功能不受內文 Regex／大小寫設定影響，也不比對父資料夾名稱。
2. Word 文件先初篩，再將候選文件排入 PDF 轉換佇列。`word_may_match` 以串流方式解析 DOCX 中的 WordprocessingML 文字，跨 run 檢查純文字樣式，第一個可能命中即返回；不建立頁碼或正式命中。初篩不區分大小寫，放寬空白及連字號，以正規化後的連續詞句比對，不以零散字元是否存在判定命中；只讀取正文、頁首頁尾、註腳、章末註及圖表等內容，不搜尋樣式定義。包含運算子的 Regex、舊式 `.doc`、動態欄位、嵌入物件或解析失敗直接轉 PDF；啟用 Regex 但樣式沒有運算子時仍使用文字初篩。圖片、編號及未使用樣式不會讓整份文件直接通過初篩，圖形文字亦納入擷取。有效 PDF 快取優先，略過文字初篩。Windows 優先使用 Microsoft Word，LibreOffice 為備援；所有標籤共用一個延遲啟動的 Word 程序，COM 初始化、匯出及清理均在轉檔執行緒進行。巨集及自動更新連結停用，來源唯讀。快取以轉換器、來源路徑、大小及修改時間識別；啟動時清理 30 天未使用項目並依 LRU 縮減至 500 MB，搜尋或批次匯出 PDF 期間停用手動清除。
3. 每份 PDF 獨立開啟。需要密碼時，`unlock_pdf` 透過可選的 `password_requested(path, incorrect)` 回呼取得密碼，使用 `Document.authenticate()` 驗證；錯誤可重試，略過則為逐檔警告。驗證通過才呼叫 `password_accepted`，之後正常擷取與匹配。損壞、空白、無文字層或無法轉換的文件仍為不中斷搜尋的警告。
4. 每頁透過 PyMuPDF `rawdict` 抽取，並明確停用 `TEXT_PRESERVE_IMAGES`，避免搜尋文字時解碼圖片資料。
5. 依閱讀順序走訪文字區塊、行、span 與字元，每個可見字元都保存頁碼與精確 bounding box。
6. 行內空白會合併，實體行界與頁面邊界保留為 `\n`，分隔字元的座標為空；預設保留行尾連字號。可選的 `SearchOptions.ignore_line_wraps` 預設關閉；啟用時，`layout_text.py` 以 RAWDICT 區塊及方向、行距、左右重疊範圍與偵測到的儲存格判斷同頁相鄰行是否為排版換行。中文邊界省略人工空格；英文保留一個空格，只有確認為排版換行時才移除 ASCII 字母間的行尾連字號。真實行內／行邊空格不移除。不同區塊、欄位或儲存格使用硬分隔，跨頁保留換行；接合後的文字對錨點而言視為同一行。表格分析只在有向量路徑時執行，偵測失敗則停用該頁接合。此為保守版面推斷，無法保證辨識所有無框線表格或被合併的段落。
7. 在完整正規化文件上搜尋。純文字會先跳脫；規則表達式採 Unicode `VERSION1 | MULTILINE`、可選完整大小寫折疊，以及單檔逾時。`^`／`$` 預設比對保留的行界，`\A`／`\Z` 限定整份文件，`(?-m)` 可停用多行錨點。`.` 仍不跨行，除非使用 `(?s)`；`\s+` 或明確的 `\n` 可跨行／跨頁，純文字空格不再跨越行界。PDF 子程序與 DOCX 初步搜尋共用編譯旗標。回歸測試涵蓋兩端錨點、頁面邊界、完整單字包覆、模式覆寫、排版接合、DOCX 段落、原始命中座標與子程序傳遞。
8. 忽略零寬度命中；其他命中只映射實際涵蓋字元的方框。
9. 命中摘要以最近的中英文標點（`，。！？；：、,.!?;:`）及段落／儲存格換行分隔為邊界，且無論有無標點，前後文都受半徑限制。摘要中的換行與空白合併成單一空格，總長度最多 160 字元；過長的命中文字亦縮略，但 `matched_text`、實際命中座標及 PDF 標示完整保留。

`SearchOptions.whole_word` 預設為 false。`compile_pattern` 將跳脫後的純文字或 Regex 包在 `(?<!\w)(?:…)(?!\w)` 中，保留選擇分支範圍、捕捉群組／反向參照編號，並支援 C++ 等以標點結尾的文字；verbose 模式行尾註解會先終止再關閉包覆群組。詞界依 Unicode 單字字元判斷，包含中文與組合字元，不做字典斷詞。PDF 子程序與 DOCX 初步擷取共用此編譯器；保守 Word 初篩仍可排入待 PDF 確認的候選。各頁 `whole_word_button` 放在大小寫與 Regex 之間，使用 1 px 的 |ab| 圖示，該頁搜尋／匯出期間停用；舊設定預設關閉，新標籤沿用目前設定。

正規化文字與 `CharacterRef` tuple 的長度永遠相同。人工加入的分隔空格帶有頁面參照但沒有方框，因此規則表達式可以跨頁，又不會產生不存在的反白區域。

## 漸進結果與並行處理

每個 `FolderTab` 各自持有小型 QThreadPool，單頁等待搜尋／匯出不會占滿其他頁的工作容量；每次搜尋使用自己的可重用 spawn PDF 子程序。應用程式共用一個 `WordConversionService` 與專用轉檔執行緒，COM 初始化、延遲啟動的 Word、轉檔與關閉均在此執行緒完成。要求以解析後來源路徑、大小與修改時間識別，依 FIFO 排程；ticket 共用 Future，取消一個訂閱不影響其他使用者，無人需要的排隊工作略過，來源改變則拒絕舊結果。有效快取不必等待轉檔。搜尋掃描以非同步方式送出候選後繼續其他檔案，Future 完成回呼將 PDF 放入無容量限制的就緒佇列，不等待 PDF 搜尋；原生 PDF 與快取可以先回報。

`PreliminaryDocument`／`PreliminaryMatch` 保存 DOCX 段落與文字位移，不提供頁碼或 PDF 矩形。`word_text.py` 接合段落內的 XML run、保留段落邊界，套用大小寫／Regex 與逾時並限制前後文；無法擷取不會排除候選。逐檔確認事件以 DOCX 完整排版或轉出 PDF 的結果替換初步列，移除假陽性，失敗時顯示錯誤預覽。`TextMatch` 保存產生該結果的渲染器所提供的頁面座標。預覽區分等待轉檔（含前方文件數）、正在轉檔與 PDF 確認；待處理時停用翻頁與剪貼簿工具。QTimer 動畫隱藏時停止；選取與請求擁有者檢查避免舊結果更新其他頁面。

取消或關閉單一標籤會停止該頁初篩與 PDF 子程序，並釋放轉檔訂閱，其他標籤繼續執行。關閉工作中的標籤先確認，再等其工作／預覽回呼清理後釋放。關閉應用程式取消所有工作，非阻塞地等待轉檔與 COM 清理。密碼對話框為非模態且綁定原工作，工作物件識別檢查拒絕過時事件。任一標籤工作或共用轉檔尚未完成時不能清除快取；清除時使全部標籤的 Word 結果失效。

加密 PDF 的子程序驗證以 Pipe 訊息往返：子程序送出需要密碼／錯誤狀態，父程序提供輸入，子程序成功後送出驗證確認，再串流命中。`SearchWorker` 發出 `PdfPasswordRequest`，UI 以非阻塞、密碼遮罩的 `QInputDialog` 回應；等待每 50 ms 檢查取消，關閉或取消時拒絕提示並終止子程序，不使用背景執行緒操作 widget。成功密碼存入視窗持有的 `PdfPasswords`，以絕對路徑、大小與修改時間識別，供重搜與每次預覽渲染重新驗證；預覽工作完成後清除自身的暫時密碼參照。密碼不放進 `SearchOptions`／結果模型、QSettings、警告或磁碟快取，不輸出解密副本。關閉視窗清除密碼，並拒收延後抵達的驗證結果。

預覽渲染與搜尋彼此獨立。每次選取會建立 `PreviewRenderWorker`，使用自己的文件 handle 開啟 PDF，在 UI 執行緒之外渲染成 `QImage` 並畫上半透明反白。單調遞增的 request ID 會淘汰較舊的選取或縮放結果；只有轉換成 `QPixmap` 與更新 widget 在 UI 執行緒進行。

預覽渲染工作在同一個已驗證的文件 handle 內抽取目前頁面的 `rawdict`（停用影像內容），建立不可變 `PageText`／`PageGlyph`／`PageLine`。文字保留行與區塊換行；逐字矩形透過 `page.rotation_matrix` 轉成顯示座標，命中標示亦套用相同轉換。`SelectablePageLabel` 依縮放與圖片原點將滑鼠座標還原，先找行再找字元，以方向判定選取端點。工具列使用單一「選取並複製文字」按鈕，圖示為文字橫線搭配選取游標。拖曳時僅畫半透明選取層，放開滑鼠後才自動複製；整頁全選亦自動複製，不修改 PDF。支援正反向選取、Esc 清除、Ctrl+C／⌘C 與右鍵選單。換頁、換檔與重繪會清除選取並停用舊文字層；過時 request ID 不得恢復文字層。Windows 剪貼簿暫時占用時以短間隔有限次重試，關閉或清除文件取消尚待複製的內容。

PdfPreview 提供主工具列使用的 editing_controls（選取並複製文字、整頁圖片、TrimBox）及狀態列使用的 status_controls（縮放、最右側頁碼與前後頁）。MainWindow 隨目前資料夾標籤切換兩組控制項，預覽本身只容納頁面堆疊。結果清單與預覽捲動區不繪製內框。整頁影像複製透過 `QBuffer` 在記憶體中將完整渲染 pixmap 編碼為 PNG，以 `QMimeData` 同時提供 `image/png` 與原生圖片資料。保留目前預覽解析度與命中標示，不包含額外繪製的文字選取底色。獨立的渲染就緒狀態避免換頁或重繪期間複製到舊頁面，不依賴文字層。Windows 透過剪貼簿擁有權判定是否需要有限次定時重試；清除文件會取消待處理的圖片複製。

取消搜尋使用 thread-safe event；父程序在等待 IPC 與文件準備時持續檢查，必要時終止 PDF 搜尋子程序。Regex 另有逾時限制，防止災難性回溯。關閉視窗時會讓待處理預覽失效，並要求取消搜尋。

預設 `README.md` 使用繁體中文，因此 GitHub 與套件說明預設顯示繁體中文；英文維護於 `README.en.md`。兩份 README 都會納入原始碼套件。

## 介面與保存設定

每個 FolderTab 的「搜尋標的」內新增有標籤的搜尋選項列，放入既有六個 34 px 按鈕並保留 4 px 間距；主工具列保留檔案、螢光筆、快取與匯出工具；右側「…」面板容納共用的外觀／整合設定與版本資訊。各標籤獨立保存及搜尋期間停用的行為不變。檔案與命中項目以垂直 QSplitter 上下排列，檔案在上，右側仍為預覽。Qt 的 splitter state 同時保存方向與尺寸，因此還原舊版狀態後強制改為垂直，既有分配比例可繼續使用。

檔案管理員整合改由「…」設定面板內的 context_menu_button 狀態按鈕註冊／解除，並保留 CLI。MainWindow 在啟動、切換標籤及操作後依實際註冊同步所有標籤，失敗時還原狀態；tooltip 說明註冊／解除，不支援的平台停用按鈕。按鈕沿用 34 px 尺寸、32 px 狀態底色與 1 px 資料夾／選單圖示。`app.parse_arguments` 接受多個位置參數及 `--` 分隔符；`open_startup_paths` 解析路徑、將檔案映射為父資料夾，於恢復工作階段後開啟標籤。僅依賴標準函式庫的 bootstrap 會在載入 GUI／PDF 引擎前將路徑交給目前使用者的主要執行個體，不自動搜尋；未傳參數時喚回視窗，--new-window 則略過轉交。封裝版使用 sys.executable；Python 安裝使用目前直譯器搭配 `-m rgpdf`，Windows 優先使用同環境的 pythonw.exe，不依賴 PATH 或工作目錄。

Windows 在目前使用者的 `HKCU\Software\Classes` 下註冊 `Directory\shell\rgPDF`、`Directory\Background\shell\rgPDF`，以及 `SystemFileAssociations\.pdf|.doc|.docx\shell\rgPDF`，不更動預設檔案關聯，分別使用 `%1`／`%V`、資料夾項目採 Document 選取模式、背景選單不設定 MultiSelectModel，命令末尾為 `-- "<placeholder>\."`。附加點號避免磁碟／UNC 根目錄的尾端反斜線影響引號解析。檔案命令直接引用 `%1`，不附加資料夾專用的 `\.`。安裝檢查涵蓋五個動作，可修復不完整或舊版註冊。移除僅刪除這五個機碼及其 command 子機碼，SHChangeNotify 更新關聯狀態。參考 [Microsoft 快顯功能表文件](https://learn.microsoft.com/en-us/windows/win32/shell/context)。

macOS 僅寫入 rgPDF 自有的 `~/Library/Services/Open in rgPDF.workflow`：Contents/Info.plist 宣告限定 Finder、接收 public.folder、com.adobe.pdf、com.microsoft.word.doc 及 org.openxmlformats.wordprocessingml.document 的服務；document.wflow 使用內建 Automator shell action，以 inputMethod=1 與安全引用的 `"$@"` 傳入資料夾。封裝 App 透過 `open -n -a <絕對 App 路徑> --args` 啟動，原始碼／Python 安裝使用直譯器命令。Shell 非同步啟動後即結束，以 `pbs -update` 更新服務探索。移除前驗證 bundle identifier，拒絕符號連結或非自有檔案，只刪自有檔案及空目錄，不修改 App 簽章或全域偏好。移動程式後需重新註冊。參考 [Apple 快速動作說明](https://support.apple.com/guide/automator/aut73234890a/mac)。測試使用隔離登錄機碼與暫存 workflow，涵蓋 Windows argv、工具列狀態／位置、CLI、重複安裝／移除與所有權檢查；macOS 專用測試會呼叫 `/usr/bin/automator`，驗證資料夾及 PDF 檔案輸入傳遞而不開啟實際 App。

`PdfPreview.trim_box_button` 為各預覽獨立、預設關閉的開關，切換頁面／命中時保留，不跨啟動保存。`PreviewRenderWorker` 將 page.trimbox 與 page.cropbox 取交集，有效且非空時僅對工作執行緒專用、未存檔的文件呼叫 set_cropbox；缺少或無法使用的範圍則保留可見頁面。符合尺寸、影像與 extract_page_text 均使用裁切後頁面；命中矩形先加上舊 CropBox 原點減去新原點的位移，再乘上新旋轉矩陣，讓偏移 CropBox 與旋轉頁面的文字選取和命中標示一致。PNG 複製沿用裁切影像，文字複製僅包含保留字元；搜尋與 PDF 匯出仍使用完整文件。回歸測試涵蓋四種旋轉、偏移 CropBox、符合縮放、文字／PNG 複製、命中標示、缺少 TrimBox 的退回行為及來源位元組不變。座標處理依據 [PyMuPDF Page 文件](https://pymupdf.readthedocs.io/en/latest/page.html)。

主工具列與狀態列按鈕保留 34×34 px 點擊範圍與置中圖示，以 QSS 四邊各 1 px margin 將移入、按下及啟用底色縮為 32×32 px，保留 8 px 圓角與原有按鈕間距。

標籤與內容間的分隔線及未選取標籤底線使用 Midlight，工作區不繪製最外層邊框。各 FolderTab 監聽 QApplication.focusChanged，更新搜尋、檔案、命中與預覽群組的 focusWithin 屬性，由 QSS 強調目前焦點所在窗格的外框。PdfPreview 將焦點導向頁面標籤，包含捲動區空白處的點擊，並在 QScrollArea 處理按鍵前接收不含修飾鍵的 Left／Right、PageUp／PageDown；原有文字複製及全選快捷鍵保留。命中選取同時接收 currentItemChanged 與 itemClicked；show_match 在檔案、命中及頁面皆相同時略過重繪，已瀏覽別頁時則返回 start_page 並重繪，保留縮放模式。回歸測試涵蓋焦點轉移、兩組翻頁鍵、頁面邊界及重點同一筆命中。

主視窗提供頂端設定工具列與資料夾標籤，每個標籤使用水平 splitter：

- 左側：上方「搜尋標的」群組包含資料夾／主檔名篩選／樣式，下方是檔案與命中結果表；工具列三態按鈕可選擇 PDF、Word 或兩者。
- 右側：完整高度的 PDF 預覽、整份文件的上一頁／下一頁切換、符合寬度、符合頁面與縮放。

正式顯示名稱為 rgPDF；命令、Python 套件、快取路徑與設定識別名稱維持 `rgpdf`。選取命中項目時開啟其起始頁；預覽箭頭逐頁瀏覽文件（包含未命中頁），並在文件邊界停用。螢光標示仍對應目前選取的命中項目。「符合頁面」取可用預覽寬度／頁寬與高度／頁高的較小比例，不受手動縮放下限限制，確保大尺寸頁面也能完整顯示。兩種符合模式都會在窗格調整大小或換頁時重新計算；手動縮放會離開符合模式。

結果表停用標頭預設的最後一欄伸展，讓各欄的調整模式生效：檔案筆數依內容取寬，檔名使用剩餘寬度。

`MainWindow` 管理 QTabWidget，`FolderTab` 各自持有表單、splitter、結果模型與預覽；主視窗安裝目前頁的工具列及狀態元件，以保留各頁選項。資料夾以解析後路徑與 Windows normcase 去重，同名標籤增加可區別的上層路徑；拖放逐一開啟有效資料夾／檔案所在目錄，其他頁工作中仍可開啟。最後一頁關閉後保留空白起始頁。FolderTabState 透過 QSettings array 保存各頁條件、splitter 與匯出目的地，恢復順序與目前頁但不還原結果、密碼或自動搜尋。舊設定建立首次工作階段，並保留為最後使用的預設值；失效路徑仍顯示但停用搜尋與匯出。外觀與僅本次工作階段有效的 PDF 密碼共用。FolderTabBar 的尺寸提示保留 32 px 標籤列，開啟資料夾按鈕移至主工具列第一個位置，採標準 34×34 px 尺寸，標籤列不再放角落按鈕。

共用的 `folderWorkspaceFrame` QFrame 容納 QTabWidget 的標籤列與內容，不繪製最外層邊框或圓角。框內布局 margins／spacing 均為零；中央布局保留左右 12 px、下方 8 px 留白，工具列與外框之間沒有頂端間隔，工具列也不繪製底線。QTabWidget 保持關閉 document mode，面板只繪製向上貼合 1 px 的頂端細分隔線，接續標籤底線，不另繪側框或底框。標籤保留頂端圓角，相鄰標籤交疊 5 px。只有相鄰標籤都未選取時，FolderTabBar 才在交界畫一小段半透明淡線。內容最小高度為 20 px、上方 padding 為 5 px，維持 32 px 標籤列。非作用中的標籤使用單色填色，並以 1 px Midlight 底線延續面板分隔線。Qt 將作用中的標籤繪製在前層，使用較亮的底色與 2 px Highlight 底線。未選取標籤下方 padding 為 6 px，選取的 2 px 底線則搭配 5 px padding，維持相同高度。自訂 20×20 px 關閉按鈕以 1 px 線條繪製 6×6 px 叉號，依資料夾元件識別觸發關閉，排序後不會關錯標籤；長標題從中間省略，完整路徑保留在 tooltip。工具列使用 Window 底色。內容區維持左右各 12 px 留白；Windows 標題列橫跨整個客戶區，其他平台工具列維持與內容對齊。

搜尋或匯出期間，搜尋按鈕改為取消；按下後要求取消，工作結束再還原搜尋，不另設取消按鈕。檔案、命中清單與 PDF 預覽均移除內層圓角框。

F3／Alt+F3 切換目前標籤的下一個／上一個命中，並可跨文件巡覽。到最後／第一個命中時，會詢問是否跳到第一個／最後一個文件；拒絕時停留原處。Ctrl++（或 Ctrl+=）／Ctrl+- 放大／縮小；Ctrl+0 將整頁符合窗格；Ctrl+Alt+0 回到 100%，依螢幕邏輯 DPI 將 PDF 每英吋 72 點換算為 Qt 邏輯像素。符合窗格可能將小頁面放大至超過 100%。F11 進入下方「全螢幕圖層、標籤列與工具收合」所述的圖層；每次進入整頁符合畫面，離開時還原原本的縮放、頁面與裁切狀態。切換頁面或文件時立即顯示載入動畫、目的檔名與頁碼；同頁縮放或符合畫面時保留目前圖片，新圖完成後才替換，不以載入畫面覆蓋。整頁符合使用不含暫時捲軸的可用尺寸，略過相同渲染要求，進入全螢幕則等待布局穩定後再渲染。離開全螢幕會明確重新顯示預覽，反覆進出也能正常還原。兩種主題的捲軸均採用無箭頭、純色圓角滑塊的扁平樣式。

跨文件巡覽在清空舊命中時阻擋清單選取訊號，最後只選取並渲染目標命中。原本清空 60 筆舊命中會啟動 60 次渲染，並重複進行密碼指紋檔案系統檢查。以章節 PDF 本機量測，F3 回呼從 5.86 秒降至 0.10 秒，畫面完成從 5.98 秒降至 0.33 秒；實際時間依電腦與檔案而異。尚未保存任何密碼時直接略過檔案指紋查詢。

設定使用 `QSettings("rgpdf", "rgpdf")`：

| Key | 意義 |
| --- | --- |
| `appearance/language` | `system`、`zh_TW` 或 `en` |
| `appearance/theme` | `system`、`light` 或 `dark` |
| `appearance/highlight_color` | `#rrggbb` 螢光筆顏色 |
| `session/tabs` | 依排序保存各資料夾條件、splitter 與匯出目的地的設定陣列 |
| `session/current_tab` | 恢復的目前資料夾索引 |
| `search/folder` | 上次選取的資料夾 |
| `export/folder` | 上次 Word PDF 匯出資料夾 |
| `search/stem_glob` | 主檔名 glob 篩選；留空不篩選 |
| `search/pattern` | 上次搜尋樣式 |
| `search/use_regex` | 規則表達式模式 |
| `search/ignore_line_wraps` | 忽略排版換行；預設關閉 |
| `search/case_sensitive` | 區分大小寫 |
| `search/whole_word` | 純文字／Regex 完整單字比對；預設關閉，各標籤獨立保存 |
| `search/recursive` | 包含子資料夾 |
| `search/scope` | `pdf`、`word` 或 `all` |
| `window/geometry` | 視窗位置與大小 |
| `window/main_splitter` | 左側／預覽比例 |
| `window/result_splitter` | 檔案／命中項目比例 |

主檔名篩選與搜尋樣式的說明圖示在各自輸入欄位左側垂直對齊，並共用 rich-text 說明彈窗，提供中英文語法說明與範例。PDF 標誌以 `QSvgRenderer` 繪製隨套件附帶的 Adobe Acrobat SVG，PDF 與 Word 單獨模式共用 16×16 px 尺寸，組合模式兩者皆為 14×14 px，將 PDF 放在左上、W 放在右下並局部交疊，保留標誌主體可辨識性；兩平台封裝均包含此 SVG，來源記錄於第三方聲明。圖示描邊共用 `SettingsButton.STROKE_WIDTH`，統一為 1 邏輯像素；品牌標誌保留原始向量圖形。各窗格操作按鈕共用 34×34 px 尺寸、4 px 內距與 4 px 元件間距；圓形色票保留 28×28 px 尺寸。`SettingsToolBar` 在 Qt 的 polish、show 與 style-change 事件後重新套用共用間距與四邊各 4 px 留白。macOS／Linux 工具列高 42 px；Windows 的整合標題列高 42 px，34 px 工具鈕在其中垂直置中，切換主題後尺寸不變。工具列的不對稱圖示以小幅垂直位移校正可見中心，與語言及配色圖示水平對齊。語言與主題按鈕各自循環三種模式；狀態按鈕啟用時沿用滑鼠移入的 `palette(midlight)` 底色，不繪製外框；背景共用 `SettingsButton.CORNER_RADIUS` 的 8 px 圓角。深色模式採初號機風格的深紫底色、螢光綠啟用圖示、綠底深色選取文字，以及橘色焦點／連結；淺色模式保留中性的啟用樣式。螢光筆顏色按鈕以置中的 16×16 px 單一色塊顯示所選顏色，瀏覽與遞迴資料夾圖示使用無填色的主題單色線條，前後資料夾共用 14×10 px 輪廓、錯位 6×6 px，前方以裁切遮住後方線條；色彩面板提供常用色與原生 `QColorDialog`。

說明圖示圓框使用 16×16 邏輯像素外緣，經 QPainter.deviceTransform 對齊裝置像素邊界，以奇偶填色環維持共用的 1 邏輯像素粗細與抗鋸齒，避免整數中心描邊的圓框在軸向邊緣過度模糊；同時支援高 DPI 的重新導向圖示輸出。

README 圖示由 `uv run python scripts/generate_toolbar_icons.py` 匯出：淺色圖片位於 `docs/toolbar/`，深色圖片位於 `docs/toolbar/dark/`。兩套圖片都使用共用按鈕繪製器，搭配主題的高對比文字色與不透明底板，以 2× 解析度輸出（68×68 px，顯示為 34×34 px）。README 的 `<picture>` 透過 `prefers-color-scheme: dark` 選擇深色圖片，並保留可讀的淺色備用圖，供忽略來源選擇的 viewer 使用。

`SearchProgressBar` 保留原進度條背景與填滿區樣式，自繪百分比文字：底層採 `Text` 色，填滿區裁切後採 `HighlightedText` 色，使深色主題的螢光綠進度上使用深色文字、未填滿區使用淺色文字；也支援由右向左及反向進度。

## 測試與封裝

Windows spec 使用 PyInstaller `COLLECT`（onedir），有版本編號的 ZIP 以 `rgPDF` 為最外層資料夾，內含 `rgpdf.exe` 與相鄰的 `_internal` 相依檔案；壓縮步驟與解壓縮後的啟動檢查均使用這個大小寫一致的資料夾名稱。啟動時不解壓縮內嵌執行環境，也不另建持久的執行環境快取。macOS 保留資料夾形式的 App bundle。自訂 runtime hook 將 PyInstaller 的 QtCore 資源註冊延後至確定需要 GUI 時，原有 plugin 環境設定照常執行。

**封裝版中的內建 Word 轉換。** 兩個 spec 都呼叫 `scripts/pyi_builtin_word.py` 的 `builtin_word_bundle()`：加入 `assets/ooxml`、以隱藏匯入指定該平台的 pywebview 後端（`winforms`／`edgechromium` 或 `cocoa`）、排除用不到的後端（GTK、Qt、Android、CEF），並把 pywebview 與其相依套件的授權檔複製到 `licenses/`。建置前需 `uv sync --extra builtin-word`；沒有安裝時 spec 會直接報錯，而不是默默產出缺少此功能的封裝（CI 在 `uv sync` 與 `uv run` 都帶上該 extra）。封裝版以 `--ooxml-worker` 重新執行自己來啟動 worker（在 `bootstrap.main` 最先處理）。Windows 冒煙測試會用 `rgpdf.exe --ooxml-worker 來源 目的` 轉換內附的 `warm.docx` 並檢查產出為 PDF；macOS 冒煙測試做同樣的事，但因 WKWebView 未驗證，失敗時只發出警告。Windows 封裝為 168 MB，其中算圖資源約 10 MB。

`bootstrap.py` 最先呼叫 `freeze_support`，讓封裝版 PDF 子程序略過 GUI IPC，再由 `cli.py` 解析參數。`instance.py` 在匯入 `app.py`、讀取設定及清理 Word 快取前，啟動有容量上限的 JSON 佇列。Windows 使用具名管線；POSIX 使用目前使用者擁有、權限為 0600 的 Unix socket，以及暫存目錄中的鎖定檔，避免同時啟動並回收過時 socket。不接受 pickle。並行首次啟動只選出一個主要執行個體；後續程序以有時限的連線／重試交付路徑，在佇列接受後離開，此時 GUI 可能尚未實際處理。關閉時停止接受。Qt timer 在 GUI 執行緒取出要求，重用資料夾標籤、還原並喚回視窗；Windows 傳送端同時授予前景權限。路徑解析及檔案系統檢查在轉交後執行，不在輕量傳送端進行。`--new-window` 建立不占用主要 IPC 端點的獨立視窗。

IPC 測試涵蓋沒有 GUI 事件迴圈時接收啟動要求、中文及空白路徑、並行端點所有權、關閉後重用、錯誤訊息、關閉時拒絕要求、匯入隔離，以及既有標籤／最小化視窗。遠端 Windows smoke test 會解壓縮實際 ZIP、啟動 GUI、轉交檔案並確認開啟父資料夾、檢查只有一個 GUI 程序，並驗證轉交追蹤沒有 GUI／PDF 匯入。只有明確設定 `RGPDF_STARTUP_TRACE` 才寫入 JSON-lines 診斷檔，預設不建立追蹤檔。原生啟動計時包含程序建立至視窗就緒；轉交完成僅代表要求已被接受。這些檢查不能據以確定先前偶發等待五分鐘的根因。

測試涵蓋純文字與 Regex、大小寫、跨頁映射、斷字合併、摘要、損壞與無文字 PDF、逐筆結果、設定、主題與預覽；另驗證 DOCX 初篩、特殊內容備援、快取略過初篩、候選與正式結果分離、轉檔期間持續初篩、已就緒 PDF 優先、子程序重用及取消清理。另涵蓋 AES 加密 PDF 的開啟／擁有者密碼、錯密碼重試、逐檔略過、免開啟密碼、預覽換頁、工作階段密碼清除，以及等待密碼時取消或關閉。

測試亦涵蓋旋轉與加密頁面的文字選取、自動複製與剪貼簿重試、整頁 PNG MIME 資料、系統功能表事件與語言切換、Word 匯出的快取重用與建立、檔名衝突、略過／覆寫、取消、檔案篩選、舊掃描結果拒絕及主視窗匯出流程。

新增測試涵蓋 FIFO／合併轉檔、獨立訂閱取消、轉檔忙碌時快取直接使用、來源變更拒絕、多標籤搜尋／匯出並行、初步結果與原生 PDF 不等待 Word、確認後無命中／失敗狀態、關閉確認與隔離、工作階段遷移／恢復及預覽狀態保存。

完整單字測試涵蓋前後綴、底線／數字、中文與組合字元、標點結尾的純文字、Regex 分支及反向參照、verbose 註解、大小寫、PDF 座標、DOCX 初步結果、子程序傳遞及各頁獨立恢復。

```shell
uv sync
uv run python scripts/check.py
uv build
```

`uv build` 會產生 sdist 與 wheel。SVG 程式圖示存放在 Python package 內，因此 editable 與正式建置都能透過 `importlib.resources` 取得。

應用程式的 SVG 圖示採等寬高輪廓與均衡留白，保留藍色折角文件及 `.*` 標誌；Windows 與 macOS 圖示產生器都沿用同一份 SVG。

本機檢查使用 `scripts/check.py`：部分測試通過不代表整套通過。完整測試成功後，將內容／環境指紋保存在 `.pytest_cache/rgpdf/full-pass.json`，涵蓋程式與資源、測試、腳本、工作流程、封裝及測試設定、鎖定相依套件、實際安裝版本、直譯器／平台與相關環境變數。僅排除專案版本欄位及文件內容；每次仍檢查三處版本一致。測試失敗會使紀錄失效；測試期間輸入改變則不記錄成功。有 `PYTEST_ADDOPTS` 時不重用或認證完整結果，`--force` 可強制重跑。一般介面修改先跑相關測試，定稿後整套跑一次；僅封裝改動才提前遠端建置測試版。CI 仍在兩平台獨立執行 `uv run --frozen pytest`。

## 發布流程

1. 在 `pyproject.toml` 與 `src/rgpdf/__init__.py` 設定相同版本。
2. 行為變更時同步更新中英文變更紀錄、README 與技術文件。
3. 本機執行 `uv run python scripts/check.py` 並啟動 `uv run rgpdf` 供手動測試；只有版本／文件更新時，可沿用指紋相同的完整通過結果。執行檔只在遠端建置。
4. 提交並推送 `main`，建立並推送不可變的 `vX.Y.Z` 標籤。
5. tag 推送觸發 `.github/workflows/publish-pypi.yml`：先建立草稿，兩平台測試與建置後平行直接上傳附件；全部工作及附件驗證通過才公開，再透過 Trusted Publishing 發布至 PyPI。
6. 發布工作流程成功後，將 `latest` 原始碼標籤移至相同 commit。

安裝文件必須使用 PyPI 的最新發布版本或會移動的 `latest` 原始碼標籤，不得寫死版本標籤；不可變版本標籤則保留給可重現的原始碼 checkout 與發布歷程。PyPI 專案必須信任儲存庫 `codemee/rgpdf`、工作流程 `publish-pypi.yml` 與 environment `pypi`，GitHub 不保存長效上傳 token。

草稿工具 `scripts/release.py` 會將版本標籤固定在受測提交，並在雙語說明記錄 SHA；重試僅能接續同一 SHA 的自有草稿，不覆寫已發布版本。透過 REST 建立草稿後，prepare 將回傳的數字 Release ID 寫入 GITHUB_OUTPUT，後續 CI 工作以 --release-id 傳入。直接依 ID 讀取並檢查標籤與提交記號，不依賴新草稿立即出現在標籤／清單查詢。手動執行未指定 ID 時仍保留已驗證身分的分頁查詢。公開前要求十個預期附件完整、非空且上傳完成。工作失敗時保留未公開草稿。僅後續 PyPI 需要的 wheel／sdist 經 Actions artifact 傳遞，停用重複壓縮；原生發布檔與對應來源包直接上傳草稿。

`scripts/package_third_party_sources.py --cache-dir ...` 每次先驗證鎖定的原生相依版本。快取 tar 不解壓到磁碟，而是串流檢查成員清單、一般檔案類型、上游固定 SHA-256 及完整的清單／README 內容；不符便重新下載驗證並重建。穩定的快取包複製為各版檔名，再產生外層校驗碼。CI key 使用來源清單及打包腳本，不包含應用程式版本。`.github/workflows/source-cache.yml` 僅在這些輸入變更（或手動觸發）時預熱主分支快取，讓不同版本標籤能重用；首次快取未就緒時仍可能下載。此快取只在 GitHub runner，與應用程式快取無關。

macOS 改由 `scripts/test_macos_startup.py` 限時等待 GUI 事件迴圈發出的選用 `gui-ready` 追蹤，再驗證檔案轉交不載入大型模組，取代固定等待八秒。只有 smoke test 設定 `RGPDF_STARTUP_TRACE` 時才寫追蹤檔；Windows 保留解壓後 ZIP 的啟動與 IPC 驗證。

## Windows 工具列標題列

`window_chrome.py` 的 `WindowTitleBar` 僅用於 Windows，主工具列改裝進固定 42 px 的頂列，切換資料夾時僅替換其中的工具列。左側 48 px 圖示格在 (12, 9) 繪製 24×24 px 的高 DPI SVG 圖示；右側三顆控制鈕各 40×42 px、零間距及外側留白。最小化／最大化採灰色 hover，關閉採 #e81123 與白叉，按下為 #c50f1f；自繪完整矩形，不受共用工具鈕的 8 px 圓角及 1 px QSS margin 影響。原工具鈕仍為 34×34 px，垂直中心同為 21 px。視窗標題繼續供工作列及 Alt+Tab 使用。視窗控制不加入 Tab 次序，鍵盤仍可使用 Alt+Space／Alt+F4。

`WindowsFrame` 由 `MainWindow.nativeEvent` 接收訊息，不替換 Qt 視窗程序，也不使用 FramelessWindowHint。WM_NCCALCSIZE 先交 DefWindowProcW 計算原生左右與下邊框，再收回標題列的上緣；最大化時加回 DPI 對應的 resize frame 與 padded border，避免內容被裁切。WM_NCHITTEST 先判斷 6 px（角落 12 px）的 DPI 縮放區，再對最大化鈕回 HTMAXBUTTON，空白工具列回 HTCAPTION，其餘回 HTCLIENT。螢幕座標以有號 16 位元解碼，再透過 ScreenToClient 與 Qt 的縮放比換成元件座標，以支援多螢幕與高 DPI。

最大化鈕的非客戶區移動訊息交 DefWindowProcW 以支援 Windows 11 貼齊版面；60 ms timer 追蹤原生 hover 與按下後移出／放開，避免卡住底色。按下／放開不交系統繪製隱藏的 caption 鈕，而是排入 Windows SC_MAXIMIZE／SC_RESTORE 系統命令。該區域由 Windows 接手時，不強制顯示 Qt tooltip，以免阻擋貼齊選單。最小化與關閉按鈕有本地化 tooltip，關閉沿用既有取消工作及清理流程。應用程式圖示開啟既有 Win32 系統功能表，「關於」及原生鍵盤操作保留。

測試直接以 Win32 訊息驗證客戶區上緣、原生邊框、各控制鈕與工具列的命中、最大化工作區、還原與最小化，並檢查淺／深色完整方格 hover 及切換標籤後的垂直對齊。參考 [Microsoft 的 Snap Layouts 文件](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-snap-layout-menu)及[自訂視窗框架文件](https://learn.microsoft.com/en-us/windows/win32/dwm/customframe)。

右側共用工具收進 `more_button` 的非阻塞 `QMenu`／`QWidgetAction` 設定面板，沿用原有三顆 34 px 圖示按鈕及 32 px hover 底色，旁邊標籤顯示目前狀態；版本文字直接取自 `rgpdf.__version__` 並可選取複製。開啟前重新讀取整合註冊狀態，語系／配色切換會即時更新面板；Esc、點擊面板外與切換資料夾標籤均可收合。整合按鈕先收合面板再走原本註冊及訊息對話框。視窗的最小化、最大化與關閉鈕保持獨立。

## macOS 工具列標題列

`mac_titlebar.py` 僅在 macOS／Cocoa 提供 `MacTitleBar`，介面與 `WindowTitleBar` 相同。保留原生標題列與紅黃綠按鈕但使其透明，Qt 內容延伸到其下：顯示前設定 `ExpandedClientAreaHint`／`NoTitleBarBackgroundHint`，並以 `ctypes`／`libobjc`（不依賴 PyObjC）為 NSWindow 加上 `FullSizeContentView`、透明標題列、隱藏標題文字，及空的 NSToolbar（`setToolbarStyle:` 用 4 unifiedCompact，2 是 Preference），讓 AppKit 排版紅黃綠按鈕，不手動移動其 frame。列高 38，左側預留 80（紅黃綠按鈕結束於約 70，保留約 14 的間距），工具列上下內距 2，使 34 高按鈕與其置中對齊。原生全螢幕（style mask 第 14 位，每 100 ms 及狀態變更時檢查）會取消左側預留並隱藏空 NSToolbar，避免遮住 Qt 工具列。空白處按住超過拖曳距離後 `startSystemMove()`，雙按切換最大化。紅黃綠按鈕大小取決於實際執行檔的 SDK（uv 的 Python 顯示舊版小按鈕，可用 `xcrun vtool -show-build` 檢查），需以打包版實機確認。Linux 維持原生標題列。

紅黃綠按鈕大小取決於實際啟動的執行檔所記錄的 SDK，與 Python、Qt 版本無關。PyInstaller 會把執行檔的 SDK 改成 Python 的版本，使用 uv 的 Python（14.2／15.0）時 macOS 26 會顯示舊版小按鈕。因此 `rgpdf-macos.spec` 在 `EXE` 之後、`COLLECT`／`BUNDLE` 之前，還原 PyInstaller bootloader 的 SDK（6.22.1 為 26.2）並重新簽章；若 bootloader SDK 低於 26 則不做任何事，且已排除 Tk 以確保安全。這使用 PyInstaller 內部的 `osxutils`，升級 PyInstaller 時須重新檢查。建置後以 `xcrun vtool -show-build dist/rgpdf.app/Contents/MacOS/rgpdf` 與 `codesign --verify --deep --strict dist/rgpdf.app` 確認；從原始碼執行（`uv run rgpdf`）一律是小按鈕。

## 全螢幕圖層、標籤列與工具收合

- `fullscreen_viewer.py`：`FullScreenViewer` 是覆蓋螢幕的獨立頂層視窗，主視窗不縮放也不隱藏，因此沒有布局或捲軸閃動。開啟時保存主預覽的 `view_state()`（縮放模式、比例、捲動）與頁碼；關閉時呼叫 `restore_view()` 並歸還借用的元件。
- `ResultsPanel`（F9）透過 `FolderTab.detach_results()/attach_results()` 將目前標籤的檔案與命令項目窗格移入；`ToolsBar`（F8）含複製、裁切、螢光筆控制與頁碼標籤。兩者皆為無邊框，由 `_DragHeader`／`_ToolsGrip` 以 `startSystemMove/startSystemResize` 拖曳與縮放，幾何保存於 `fullscreen/results_geometry`。半透明縮放邊框使用 alpha 1 填色，因為 Windows 上 alpha 0 像素會穿透點擊。
- 頁面排列（`fullscreen/page_layout`：single/spread/cover，按鍵 1/2/3）：`PreviewRenderWorker` 合成一或兩頁（`spread_start`、`spread_slots`、`spread_neighbor`），`merge_page_texts` 為第二頁文字加上位移，使選取與命中標示在兩頁都有效。簡報模式原地換頁，不顯示載入遮罩；`PdfPreview.match_shown` 將 F3／Alt+F3 的巡覽同步到圖層。
- `FolderTabs`（QFrame + QTabBar + QStackedWidget，API 相容 QTabWidget）使標籤列在 Windows 可放進 `WindowTitleBar.tabs_host`；`drag_hit` 將標籤列空白處視為標題列。
- 工具收合：各 `FolderTab` 宣告 `tool_groups`；`fit_tools(width)` 以群組為單位保留放得下的工具（標籤列至少保留 `MIN_TABS_WIDTH` = 220 px），其餘收進 `>>` 面板，面板內為轉送 `click()` 到原按鈕的複製按鈕。以新增／移除 action 取代隱藏，因為隱藏 `QWidgetAction` 會停用其元件；僅在可見時（`showEvent`、`resizeEvent`）進行計算。
- 圖示：`SettingsButton` 圖形為手繪，依 `GLYPH_BOUNDS`／`GLYPH_SIZE` 縮放為長邊 18 px；以 `scripts/generate_toolbar_icons.py` 重新產生 README 圖片。
macOS 圖示（`assets/rgpdf-macos.png`，也是 `build-assets/rgpdf.icns` 的來源）把圖案放在自己的 Apple 範本 squircle 上（1024 px 畫布中 824 px，附柔和陰影），與 Finder、App Store 等系統 App 一致；否則 macOS 會替透明背景的圖示加灰色底板，滿版圖示又會顯示得過大。以 `uv run --with pillow python scripts/export_macos_icon.py` 重新產生（Pillow 不是 App 相依套件）；`scripts/generate_macos_icon.py` 再用 Qt 與 `iconutil` 由它建立 `.icns`。打包版的 Dock 圖示交給 bundle 的 `.icns`，執行期不呼叫 `setWindowIcon`，因此是否執行中都不會改變大小；macOS 從原始碼執行時使用同一張 squircle PNG。
