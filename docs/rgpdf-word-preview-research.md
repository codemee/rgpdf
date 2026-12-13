# rgPDF Word 預覽整合研究報告

日期：2026-12-13
目的：評估在不要求使用者安裝 Microsoft Office / LibreOffice 的前提下，為 rgPDF（或 repdf）加入 Word 文件預覽，並將搜尋命中以螢光筆效果標示在預覽頁面上。

## 1. 背景與需求

- rgPDF 是 PySide6 + PyMuPDF 的跨平台桌面應用，搜尋 PDF 與 Word 文件（.doc/.docx），支援純文字與正規表示式、跨行與跨頁命中、行尾斷字還原，預覽已有逐字元螢光標示與可自訂顏色。
- 目前 Word 文件的處理方式：轉換為快取 PDF 後走同一套搜尋/預覽管線。Windows 上優先用 Microsoft Word，LibreOffice 為跨平台 fallback；兩者至少其一必須已安裝才能搜尋 Word 檔。
- 需求：拿掉對 Office/LibreOffice 的相依。搜尋維持 rgPDF 自己的實作（regex、跨行、斷字還原），只需要「Word 預覽 + 在預覽上標示命中區段」。
- 螢光樣式需與 rgPDF 現有樣式一致：淡黃半透明、方角、無邊框、逐字元色塊（字元間有小間隙）、色塊高度約等於字級。

## 2. 候選方案評估

### 2.1 officeview（julianshen/officeview）

- React 元件庫（v0.12.1，MIT），在瀏覽器以 HTML canvas 渲染 DOCX/XLSX/PPTX/ODT/RTF，無伺服器、無外掛、無 HTML 轉換。
- 問題：綁 React；搜尋 API 未獨立驗證。整合進 PySide6 仍需 webview，且要帶 React 執行環境。
- 結論：不採用，改評估框架無關的 @silurus/ooxml。

### 2.2 @silurus/ooxml（yukiyokotani/office-open-xml-viewer）

- MIT 授權，框架無關的 vanilla TypeScript；Rust 解析器編譯為 WASM，Canvas 2D 渲染 DOCX/XLSX/PPTX，不需 Office/LibreOffice 或伺服器轉換。
- 專案非常活躍（8,500+ commits、172 個 release），定位為唯讀檢視器；其 scope 明寫 annotation / external-tool integration 在範圍內，指定區段標示 API 有機會貢獻回上游。
- 內建搜尋標示 API：`findText` / `findNext` / `findPrev` / `clearFind`，`findHighlightColors = { match, active }`（CSS 顏色字串，可帶透明度）。
- 另有實驗性 legacy add-on 可讀 .doc/.xls/.ppt 子集，以及 OpenDocument add-on（.odt/.odp/.ods）。
- 注意：程式碼由 AI coding agents 撰寫，還原度宣稱需以真實文件實測（已實測，見第 3 節）；CJK 字型使用系統字型。

### 2.3 移植到 Python

- 結論：完整移植不可行/不值得。解析 DOCX 容易（zip + XML，python-docx 現成），但斷行、分頁、表格欄寬、浮動圖片繞排、頁首頁尾的排版引擎是核心工程，且要與 Word 結果對齊，屬數月到人年等級。
- 只搬 WASM 解析器（wasmtime）也不夠：排版與繪製在 TypeScript 層，缺的正是最難的部分。
- Python 原生替代：mammoth 轉 HTML + Qt QTextDocument 排版，螢光自繪。純 Python、無 webview，但還原度明顯較低（分頁非 Word 分頁、複雜表格/浮動圖片/頁首頁尾會跑版），屬「內容預覽」而非「文件預覽」。

### 2.4 整合方式總覽（採用 @silurus/ooxml 時）

- 使用者端零安裝：套件是 JS + WASM 檔案，打包時隨程式出貨，webview 從本機檔案載入，不連網、不需 Node、不需 Office/LibreOffice。
- 專案端代價：需加入 QtWebEngine（PySide6-Addons，不在 Essentials）。打包體積明顯增加（Chromium 引擎等級，幾十到上百 MB）；PyInstaller 需處理 QtWebEngineProcess 執行檔與資源檔，Windows/macOS CI 建置需調整驗證。
- 建置時需取得 ooxml dist 檔案（含 .wasm）：可 vendor 進 repo，或建置流程以 npm 取得；執行時不需 Node。
- WASM 從 file:// 載入在 QWebEngine 有限制，通常需自訂 scheme handler 或調整 LocalContentCanAccessFileUrls，整合初期應先驗證。
- .doc 格式：ooxml 主力為 DOCX，.doc 僅實驗性 add-on。拿掉 Word/LibreOffice 後，.doc 需放棄或保留轉檔 fallback。

## 3. 原型實測結果

測試文件：ch01.docx（約 25 MB，書籍章節，含大量圖片、頁首頁尾、註腳定義）。
環境：@silurus/ooxml 0.91.2、無頭 Chromium（Playwright）、本機 HTTP server。
原型程式位於 officeview-proto/（index.html、slices.html、style.html 等）。

### 3.1 渲染還原度

- 渲染成功：73 頁、111 張圖片，載入加排版約 5.6–6.9 秒（大檔；一般文件應快很多，整合時需顯示載入狀態，viewer 有 progressive layout 可先顯示）。
- CJK 正常；標題、粗體、紅/綠色底線術語、項目符號與編號清單、圖片框線與圖說正確呈現，無明顯跑版或缺圖。
- 清單段落左邊界有波浪/虛線小記號、底部註記段落有左框線記號：不確定是原文件段落框線/修訂標記的忠實呈現或渲染瑕疵，需與 Word 對照判定。
- 未驗證（此文件測不到）：表格、註腳參照、頁首頁尾文字的還原度；73 頁分頁是否與 Word 一致（無 Word 基準）。

### 3.2 內建搜尋標示（findText）

- `DocxScrollViewer` 公開 API：`load(source)`、`pageCount`、`waitUntilLayoutComplete()`、`scrollToPage(index)`、`findText(query, {caseSensitive?}) → Promise<FindMatch[]>`（每筆含 matchIndex、text、location.page，page 為 0-based）、`findNext()/findPrev()`（會捲動到命中處）、`clearFind()`。
- 搜尋「技能」64 個命中、45 ms，與 document.xml 原始計數完全一致；「浮水印」42 個亦一致。
- 純文字比對、非 regex（搜 `.*` 回 0）；預設不分大小寫（skill 14 vs caseSensitive 7）。
- 跨 run 搜尋可行（「打包成技能」「技能（Skill）」皆可找到）。
- findText 後不自動跳轉，第一次 findNext 到第 0 個命中並捲動過去；findPrev 正常回退。
- 限制：rgPDF 的 regex/跨行/斷字還原命中無法直接用 findText 對位（傳實際命中字串在跨行時可能找不到），因此需要指定區段標示（第 3.3 節）。

### 3.3 指定區段標示（slices）實測

查型別定義（dist/types/docx.d.ts）並實跑驗證：

- 內部命中即 run slices：`MatchRunSlice { runIndex, start, end }`，一個命中由一或多個「第幾個 run 的第 start–end 字元」組成，跨 run/跨行命中天然以多個 slice 表示。
- `runIndex` 語意已確認：就是該頁 `collectPageRuns(pageIndex)` 回傳陣列的索引，start/end 為該 run text 內的字元位移。注意 runs 座標與傳入的 width 綁定，collect 與 render/highlight 必須用同一寬度。
- 螢光層公開匯出：`buildDocxHighlightLayer(layer, runs, matches, cssWidth, cssHeight, measureForFont, colors?)` 與 `DocxHighlightMatch { slices, active }`。`measureForFont` 用一般 canvas measureText 即可。
- `DocxDocument.collectPageRuns(pageIndex)` 公開回傳每頁 runs（含 text、座標、clusterBoxes、paragraphId、sourceRunIndex、source.path、source.story）。
- 跨段落 regex 實測成功：`/基礎操作隨著\s*AI\s*Agent/` 命中從章標題跨到內文第一段，換算 5 個 slices，標示精準落在兩處。一般 regex `/技能|浮水印/` 106 個命中標示正確，其中「浮水印」被行尾斷成兩行，兩段皆正確標示。
- 跨頁命中：slices 依 page 分組、每頁各畫自己的 highlight layer（DocxHighlightMatch 本身不帶 page，呼叫端自行分組）。

串接文字實況（搜尋文字來源的關鍵發現）：

- 全文 14,275 字、2,793 runs。body 文字與 document.xml 的 w:t 串接完全一致（14,138 字，空格數相同），沒有多字或少字。
- 段落之間沒有任何分隔字元（無 \n、無 \t），標題直接黏內文。段落邊界只能從 source.path 變化推得（path 為單元素陣列，如 [0]、[2]、[4]，跳號處應為非文字區塊）；paragraphId 只出現在 footer runs。
- 頁尾頁碼混在串接文字裡（每頁最後一個 run，story=footer，文字 "1"…"73"，共 137 字）。搜尋前應依 source.story 過濾 header/footer，否則 regex 會命中頁碼、跨頁命中被污染（實測出現「。39建立技能」假相鄰）。
- 112 個空文字 runs 為 inline object（圖片），不影響位移。
- run 切分很細（英文詞、空格常自成 run），跨 run 命中是常態，slices 換算必須處理（已驗證可行）。
- 建議：搜尋文字直接取自 collectPageRuns 串接（過濾 header/footer、依需要插入段落分隔），位移與標示天生對齊，不必與 rgPDF 自己抽取的文字對位。

效能（無頭 Chromium，本機 server）：

- 載入加排版：5.6–6.9 秒（25 MB 大檔）
- 逐頁 collectPageRuns 73 頁合計 114–118 ms（平均 1.6 ms/頁）
- regex 搜尋加 slices 換算：235 個命中 1.3–2.6 ms
- renderPage 單頁 39–52 ms；buildDocxHighlightLayer 0.3–2.2 ms

### 3.4 螢光樣式對齊 rgPDF

- 顏色：API 僅 match/active 兩個 CSS 顏色欄位。由 rgPDF 截圖取樣，色塊在白底上為 #FFF3A6，換算 `rgba(255,220,0,0.35)`；原型截圖取樣結果完全一致。active 顏色從截圖看不出是否不同，先同色。
- 形狀：內建 highlight layer 同行命中合併成一塊，色塊高度用 run 的 highlightBounds（實測 35.3 px，字級 20.2 px，約 1.75em），明顯高於字形，與 rgPDF 逐字元、約字級高度的樣式不同。
- 逐字元自繪可行：clusterBoxes 全文件 2,681 個有文字的 run 全部具備，共 14,275 個 cluster，每個 cluster 正好一個字元（start/end 為字元位移，x 為相對 run.x 偏移），不需 measureText 推算（程式仍留 fallback）。clusterBoxes 無 y/height，垂直方向自訂：色塊高 = fontSize × 1.1，在 highlightBounds 內置中上移 0.07em；字元左右內縮 max(0.5px, 字寬 3%) 形成間隙。自繪函式約 28 行（核心約 20 行）。
- 剩餘差異：間隙寬度原型約字寬 6%，rgPDF 標題「5-1」約 10% 以上（inset 調至字寬 5% 即可）；高度比例 1.1em 為估計值；英數字、壓縮標點、RTL/transform run 的逐字元位置未驗證。

## 4. 整合路線（三選一）

1. 完全不 fork、自組預覽：DocxDocument.renderPage + collectPageRuns + 自繪逐字元 highlight layer 全為公開 API，本次實測即此方式。工在 UI：捲動虛擬化、縮放、選取層需自己做。
2. 最小 patch（建議）：給 DocxScrollViewer 加 `highlightMatches(matches)`，把傳入 slices 塞進既有 find 狀態，重用其捲動/縮放/findNext 跳轉；搜尋文字由 collectPageRuns 串接取得。估計數十行 TypeScript，不碰 Rust/WASM 與排版；樣式參數（className/style）可一併加入。有機會貢獻回上游，減少 fork 維護。若改動僅在 TypeScript 層，可沿用官方發布的 WASM，不必自編 Rust；但 fork 需跟上游同步（專案更新頻繁），patch 應保持最小。
3. 維持 findText 傳命中字串：零改動，但 regex/跨行/斷字還原命中對位風險仍在。已被實測證明不必要，不建議。

PDF 預覽維持現有 PyMuPDF 管線不動，僅 Word 走新路徑。

## 5. 風險與未驗證事項

- 表格、註腳、頁首文字的渲染還原度與 runs 順序未驗證（測試文件無表格、頁首無文字、無註腳參照）；source.path 在表格情境的形狀未知。
- 分頁與 Word 是否一致未驗證。
- collectPageRuns 在 worker mode 下的行為未驗證（實測為 main mode）。
- QWebEngine 載入本機 WASM（file:// 限制）未驗證，需自訂 scheme handler 或設定調整。
- QtWebEngine 打包體積與 PyInstaller/CI 調整未實測。
- .doc 支援：僅實驗性 add-on，需決定放棄或保留轉檔 fallback。
- 大檔載入約 6 秒，需載入狀態 UI 與 progressive layout 策略。
- 上游專案由 AI coding agents 撰寫且更新頻繁，API 穩定性與長期維護需留意；建議鎖定版本並保留升級驗證流程。

## 6. 建議下一步

1. 補測一份含表格、註腳、頁首文字的文件，驗證渲染與 runs 順序。
2. 驗證 QWebEngine 本機 WASM 載入與最小打包（Windows/macOS）。
3. 決定整合路線（自組預覽 vs 最小 patch）；若走 patch，先向上游提 issue 確認 highlightMatches API 是否接受。
4. 決定 .doc 的去留。

## 7. QtWebEngine 整合驗證（2026-12-13）

原型：`prototypes/word-preview/`（`index.html`、`run_qt.py`），測試文件為含表格的「開咖啡店決策報告.docx」。

- 載入：自訂 `app://` scheme 由 Python 回傳檔案，ES module 與 `docx_parser_bg.wasm` 皆可載入，不需 Node、不連網、不走 `file://`。scheme 必須設 `FetchApiAllowed`，否則 `fetch` 被擋。
- 渲染與搜尋：2 頁、首次載入加排版約 1.9–2.5 秒，`findText('咖啡')` 35 個命中。表格與頁首還原度尚待肉眼對照 Word。
- PyInstaller 打包後可正常執行（`QtWebEngineProcess` 自動啟動）。原型總大小約 572 MB，移除 devtools `.pak` 後約 489 MB；`Qt6WebEngineCore.dll` 單檔 195 MB，ooxml dist 約 21.5 MB。可再瘦身：`translations/` 約 53 MB、`qml/` 約 24 MB、`opengl32sw.dll` 19.7 MB（尚未驗證移除後是否仍可執行）。
- 對照 tubetran：該專案用 pywebview（系統 WebView2/WKWebView）加本機 uvicorn，體積小，但視窗無法嵌入 PySide6 主視窗。
- 未驗證：macOS 打包與 CI、瘦身後可執行性、表格/註腳/頁首渲染。

## 8. 實作結果與取捨（2026-12-13）

最終採用「轉檔器」路線，而不是嵌入預覽：以 `@silurus/ooxml` 在隱藏的系統 Web 視圖中渲染每頁，輸出「頁面圖片＋不可見文字層」的 PDF，作為第三個轉檔器（與 Word、LibreOffice 並列），搜尋、預覽與螢光沿用既有 PDF 管線。

- 使用 pywebview（系統 WebView2）而非 QtWebEngine：不增加約 375 MB 的 Chromium，視窗不需嵌入主視窗，以子行程執行。
- 使用者可在設定面板選擇轉換方式（自動／僅 Word／內建／內建快速），預覽結果不佳時可切回 Word。
- 實測（73 頁、23.8 MB）：191 秒 → 41 秒（完整品質）／18 秒（快速）。瓶頸依序為逐字 `insert_text`（改為原始內容串流）、隱藏視窗節流（關閉節流參數）、`toBlob` 節流（改 `toDataURL`）；Web 視圖到 Python 的傳輸僅約 25 毫秒／頁。
- 仍未處理：PyInstaller 封裝、macOS（WKWebView）、註腳與頁首的渲染驗證、分頁與 Word 是否一致、`.doc` 支援。

技術細節見 [docs/TECHNICAL.zh-TW.md](TECHNICAL.zh-TW.md)；原型與剖析腳本在 `prototypes/word-preview/`。