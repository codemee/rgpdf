# rgPDF

繁體中文 · [English](https://github.com/codemee/rgpdf/blob/v0.1.20/README.en.md)

rgPDF 是一套跨平台桌面工具，可使用純文字或規則表達式搜尋具有文字層的 PDF 與 Word 文件。每筆命中會在找到時立即顯示，並可在非同步頁面預覽中查看精確且可自訂顏色的螢光筆標示。

名稱中的 **rg** 是向文字搜尋工具 **ripgrep** 致敬。

Windows 版以主工具列兼任標題列，標籤列整合在標題列左側、工具靠右；視窗過窄時，工具以群組為單位收進「>>」面板：左側應用程式圖示為 24×24 px，上下各留白 9 px，整列高 42 px；右側最小化、最大化／還原與關閉鈕同列置中。關閉鈕滑過時紅底白色叉號，其餘兩鈕為灰底；底色填滿整格、不加圓角。工具列空白處可拖曳，雙按切換最大化；視窗邊緣可縮放，左側圖示或 Alt+Space 可開啟含「關於 rgPDF」的系統功能表。macOS／Linux 保留原生標題列。

## 功能

- 多資料夾標籤，各自保留搜尋條件、結果與預覽；可同時搜尋或匯出 Word PDF。

- 可選擇搜尋 PDF、Word 文件（`.doc`、`.docx`）或兩者，並可選擇是否包含子資料夾。
- 支援純文字、規則表達式、區分大小寫與完整單字。
- 支援需要密碼的 PDF：可重試、略過單一文件，並沿用已驗證密碼預覽。
- 支援跨行、跨頁匹配與行尾英文斷字合併。
- 每找到一筆結果就立即顯示，搜尋期間介面仍可操作。
- 檔案、命中段落與 PDF 頁面預覽三個連動區域。
- 逐字元反白座標與可自訂的螢光筆顏色。
- 繁體中文／英文介面，以及系統／淺色／深色主題。
- 保存搜尋與外觀偏好。

點選預覽頁面或其空白區域即可取得輸入焦點，以 ←／→ 或 Page Up／Page Down 翻到前後頁。搜尋標的、檔案、命中項目與預覽窗格會以外框強調目前焦點所在位置。翻頁後再次點選同一筆命中，也會返回該命中的起始頁；已在該頁時不重複載入。標籤列下方使用較淡的細分隔線。

rgPDF 可搜尋 PDF 的文字層。啟用[內建 Word 元件](#word-處理方式)後，也可直接搜尋 DOCX，不產生 PDF 快取。rgPDF 不會執行文件巨集、不執行 OCR，也不修改來源檔案。

DOCX 搜尋會先顯示不含頁碼的初步文字命中。命中頁面排好後即可預覽，顯示暫定頁碼與螢光標示。全檔排版完成後，會以正式結果取代初步命中。舊式 `.doc`、系統 WebView 不可用或無法直接排版的文件，可改走 PDF 轉換佇列。開啟資料夾不會自動搜尋或轉檔。

每份 DOCX 確認命中後，rgPDF 會先準備第一個命中頁並顯示結果，再趁排版仍開著、快取還有空間時，在背景準備其餘命中頁。已快取的頁面可直接顯示，省去重新排版的時間。每個視窗的記憶體快取上限為 64 MiB，關閉視窗後即清除。

換關鍵字時，可以沿用未修改 DOCX 的文字、頁碼與標示座標。每個視窗會為這些索引保留最多 32 MiB 記憶體。新命中頁若需要首次產生預覽，會在索引搜尋結果顯示後再準備。

「搜尋標的」窗格內的「完整單字」預設關閉，位於「區分大小寫」與 Regex 之間。啟用後，命中前後不能緊接 Unicode 單字字元（字母、數字、底線等）：例如 `cat` 可命中 `cat`、`cat-cat`，不會命中 `catalog`、`bobcat` 或 `cat_1`。純文字與 Regex 都適用，也可搭配區分大小寫；DOCX 初步結果與 PDF 正式結果使用相同設定。中文連續字元視為同一段單字字元，不進行自然語言斷詞。設定由各標籤獨立保存，搜尋期間停用切換。

預設保留 PDF 的行界、換頁及行尾連字號，Regex 的 `^`／`$` 直接比對每行開頭／結尾，不需要額外輸入 `(?m)`。例如 `^\d+-\d+` 可找行首章節或頁碼。使用 `\A`／`\Z` 限定整份文件；`(?-m)` 可關閉多行錨點。跨行／跨頁可用 `alpha\s+beta`，或以 `\n` 指定換行；`.` 預設不跨行，`(?s)` 可讓它跨行。純文字中的空格不會自動比對換行。

工具列 Regex 按鈕旁的「忽略排版換行」預設關閉。啟用後，會依文字區塊、相鄰行位置及偵測到的表格儲存格接合排版換行：例如 `循環` 換行 `緩衝區` 可搜尋 `循環緩衝區`，英文 `buffer` 換行 `size` 保留詞間空格，`inter-` 換行 `national` 合併斷字。行內實際空格保留，段落／欄位／不同儲存格不主動接合，跨頁保留換行。Regex 套用在此正規化後的文字上，因此已接合的行視為同一行；預覽仍標示原本每行的字元位置。此設定會保存。

## 使用方式

搜尋遇到需要密碼的 PDF 時會提示輸入，密碼以遮罩顯示；輸入錯誤可重試，按「略過此檔」則繼續搜尋其他文件，並於完成後列入警告。同一份文件在本次程式工作階段內可沿用已驗證密碼搜尋、預覽、換頁與縮放；關閉程式即清除，來源檔案變更後會重新驗證。密碼不寫入設定、搜尋結果或快取，也不產生解密後的 PDF 副本。

在左上「搜尋標的」窗格按「瀏覽」、按主工具列最左側的開啟資料夾按鈕，或將檔案／資料夾拖放到視窗，即可開啟資料夾標籤。檔案使用所在資料夾，多項拖放逐一處理；已開啟的資料夾直接切換，不重複建立，搜尋或匯出期間也可繼續開啟標籤。輸入文字或規則表達式後按「搜尋」，選取檔案及命中段落即可查看預覽。狀態列顯示目前標籤的進度與其他背景工作數量，取消按鈕只作用於目前標籤。

各標籤獨立保存搜尋樣式、主檔名篩選、檔案類型、搜尋選項、結果、預覽頁面、縮放與捲動位置。新標籤沿用目前搜尋條件，清空結果，匯出目的地預設為新資料夾。標籤可拖曳排序及關閉，同名資料夾會補上上層路徑，滑鼠停留可查看完整路徑；關閉工作中的標籤會詢問是否取消，確認後清理該頁工作。每個標籤一次執行一個搜尋或匯出，不同標籤可同時進行。下次啟動恢復標籤順序、目前標籤、各頁條件與匯出目的地，不恢復結果、不自動搜尋。語言、配色與螢光筆顏色全視窗共用。

標籤列與內容區不再加上最外層圓角框，緊接工具列下緣，不另畫工具列底線或加入頂端間隔。工具列底色與主視窗一致，標籤列採精簡的 32 px 高度。相鄰圓角標籤略微交疊，各自使用單色底色。兩個非作用中標籤的交界有一小段淡線。作用中的標籤置於前層，使用較亮的底色與強調底線（淺色為藍色，深色為螢光綠）；非作用中標籤的底線延續標籤列和內容之間的細分隔線。關閉按鈕使用細線 ×，滑鼠移入才顯示底色。內容區保留左右各 12 px 留白；Windows 的工具列標題列橫跨客戶區，其他平台的工具列仍與內容邊界對齊。

搜尋或匯出期間，搜尋按鈕改為取消；按下後要求取消，工作結束再還原搜尋，不另設取消按鈕。檔案、命中清單與 PDF 預覽均移除內層圓角框。

F3／Alt+F3 切換目前標籤的下一個／上一個命中，並可跨文件巡覽。到最後／第一個命中時，會詢問是否跳到第一個／最後一個文件；拒絕時停留原處。Ctrl++（或 Ctrl+=）／Ctrl+- 放大／縮小；Ctrl+0 將整頁符合窗格；Ctrl+Alt+0 回到 100%，依螢幕邏輯 DPI 將 PDF 每英吋 72 點換算為 Qt 邏輯像素。符合窗格可能將小頁面放大至超過 100%。F11 進入全螢幕：在主視窗上疊一層只顯示 PDF 的圖層，主視窗本身不縮放；每次進入都整頁符合畫面，離開（F11 或 Esc）時還原原本的縮放、頁面與裁切狀態。全螢幕沿用主視窗的裁切、文字選取與螢光筆設定，並提供下列操作：

| 快捷鍵 | 全螢幕功能 |
| --- | --- |
| F9 | 顯示／隱藏浮動結果面板（整合檔案與命令項目窗格，預設顯示，可拖曳與調整大小） |
| F8 | 顯示／隱藏浮動工具列（複製文字／圖片、裁切、螢光筆顏色、目前頁／總頁數） |
| 1／2／3 | 單頁／對頁／首頁當封面 |
| F3／Alt+F3 | 下一個／上一個命中（可跨文件） |
| Ctrl++／Ctrl+-／Ctrl+0 | 放大／縮小／整頁符合 |
| F11／Esc | 離開全螢幕 |


切換頁面或文件時立即顯示載入動畫、目的檔名與頁碼；同頁縮放或符合畫面時保留目前圖片，新圖完成後才替換，不以載入畫面覆蓋。整頁符合使用不含暫時捲軸的可用尺寸，略過相同渲染要求，進入全螢幕則等待布局穩定後再渲染。離開全螢幕會明確重新顯示預覽，反覆進出也能正常還原。兩種主題的捲軸均採用無箭頭、純色圓角滑塊的扁平樣式。

手動清除 Word 快取會移除各標籤透過轉檔取得的結果，保留直接搜尋的 DOCX 和 PDF 結果；任一標籤工作或共用轉檔尚未完成時不能清除。

「文件資料夾」下方的「主檔名篩選」可限制要搜尋的檔案，留空時不篩選。點擊輸入欄位左側的說明圖示，可查看語法說明與範例。此欄位比對不含最後一個副檔名的完整主檔名，不區分大小寫；支援 `*`（任意字串）、`?`（單一字元）、`[abc]`、`[0-9]` 與 `[!abc]`。例如 `ch0*` 會包含 `ch01.pdf`、`ch02.docx`，排除 `ch1.pdf`、`ch2.docx`；`ch01` 則只比對完全相同的主檔名。篩選會在讀取 PDF 或轉換 Word 前執行，並搭配檔案類型與子資料夾設定；此欄位會保存至下次啟動，不受文字搜尋的 Regex 與區分大小寫設定影響。

使用工具列的「將 Word 檔匯出為 PDF」可勾選目前資料夾中的 `.doc`／`.docx`，再指定輸出資料夾。清單沿用主檔名篩選及子資料夾設定，不受搜尋檔案類型或搜尋樣式影響；沒有符合條件的 Word 檔時按鈕停用，圖示使用不透明的淺色版本，交疊處不透出後方標誌；Word 暫存鎖定檔不列入。每份檔案以原主檔名加上 `.pdf` 匯出到指定資料夾，不保留子資料夾結構。已有有效 PDF 快取就直接複製，否則先透過 Microsoft Word／LibreOffice 轉檔寫入共用快取，再匯出；不修改來源。預設略過既有同名 PDF，可勾選覆寫；若所選 Word 檔會產生同名 PDF，須先取消重複項目的勾選。狀態列顯示匯出進度，可取消後續作業；已匯出檔案與已完成的快取會保留，個別失敗不會中止其他檔案。

預覽窗格的「上一頁／下一頁」會逐頁瀏覽整份文件，包含未命中頁；選取命中項目窗格中的其他段落即可跳至其命中頁面。「符合頁面」會依預覽區域的寬度與高度完整顯示整頁，並隨窗格大小調整；「符合寬度」則可用較大尺寸閱讀。

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/trim_box.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/trim_box.png" width="34" height="34" alt="依 TrimBox 裁切預覽"></picture>「依 TrimBox 裁切預覽」位於縮放工具的右側，預設關閉。啟用後依 PDF 每頁的 TrimBox 成品範圍去除外圍區域，搭配「符合寬度／頁面」可放大閱讀；再次按下恢復完整預覽。這不是自動偵測文字邊界：沒有 TrimBox 或範圍無效時，保留原本可見頁面。切換頁面或命中時保留開關狀態，各資料夾標籤獨立，關閉程式後不保存。裁切只影響預覽與複製到剪貼簿的 PNG／可選取文字，不修改來源、搜尋範圍或 Word PDF 匯出內容。

主工具列提供 <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/select_text.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/select_text.png" width="34" height="34" alt="選取並複製文字"></picture>「選取並複製文字」工具，預設啟用。以滑鼠拖曳選取目前頁面的文字，放開滑鼠後即自動複製到剪貼簿；拖曳期間不會重複寫入。Ctrl+A／⌘A 可選取並複製整頁文字，Esc 清除畫面選取。支援中文、跨行、縮放與旋轉頁面，以及已解鎖的加密 PDF；換頁、換檔或重新縮放會清除選取。沒有文字層的頁面無法選取文字，原命中標示仍保留。

選取並複製文字、複製整頁圖片及裁切功能移至主工具列；縮放按鈕放在狀態列，頁碼及前後頁按鈕位於狀態列最右側。<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/copy_page.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/copy_page.png" width="34" height="34" alt="複製目前頁面為 PNG"></picture>「複製目前頁面為 PNG」會將目前預覽範圍的完整影像放入剪貼簿，可直接貼入支援圖片的應用程式。影像採目前預覽解析度，包含命中標示與捲動區外的內容，不包含工具列或文字選取底色；不建立磁碟檔案。沒有文字層的頁面亦可複製，載入期間按鈕會停用。

下表先列出「搜尋標的」窗格的選項，再列出主工具列的功能；滑鼠停留可查看目前設定，三態按鈕每按一次切換一個狀態。

狀態按鈕啟用後會持續顯示與滑鼠移入相同的底色。深色配色採初號機風格：深紫底色、螢光綠的選取與啟用狀態，搭配少量橘色焦點與連結；文件預覽保留原始頁面顏色。

工具列右側的「…」左側不加分隔線，按下可開啟設定面板，包含檔案管理員整合、語言、配色與目前版本；左側以分隔線分組：開啟資料夾與 Word 匯出 PDF；裁切與螢光筆顏色；複製文字與圖片；清除快取。子資料夾、檔案類型、區分大小寫、完整單字、Regex 與忽略換行均位於各標籤的「搜尋標的」窗格，不會出現在主工具列。「關於 rgPDF」位於 Windows 主視窗左上角應用程式圖示的系統功能表（亦可按 Alt+Space 開啟）；macOS 使用原生應用程式功能表，其他平台則位於 rgPDF 功能表，可查看版本、授權與原始碼連結。

| 圖示 | 功能 | 操作說明 |
| --- | --- | --- |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/recursive.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/recursive.png" width="34" height="34" alt="父子資料夾"></picture> | 包含子資料夾 | 切換是否遞迴搜尋子資料夾。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/scope_pdf.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/scope_pdf.png" width="34" height="34" alt="PDF"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/scope_word.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/scope_word.png" width="34" height="34" alt="Word"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/scope_all.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/scope_all.png" width="34" height="34" alt="PDF 與 Word"></picture> | 搜尋檔案類型 | 循環切換 PDF → Word（DOC／DOCX）→ 兩者。搜尋 Word 需已有 Windows Microsoft Word 或 LibreOffice。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/case.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/case.png" width="34" height="34" alt="Aa"></picture> | 區分大小寫 | 切換搜尋時是否區分大小寫。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/whole_word.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/whole_word.png" width="34" height="34" alt="完整單字"></picture> | 完整單字 | 僅比對完整單字，適用於純文字與 Regex，預設關閉。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/regex.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/regex.png" width="34" height="34" alt="規則表達式"></picture> | 規則表達式 | 切換 Regex；搜尋欄旁的說明圖示提供語法範例。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/line_wrap.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/line_wrap.png" width="34" height="34" alt="Line wrap"></picture> | 忽略排版換行 | 接合相鄰行的中文文字、保留英文詞間空格與原座標標示；預設關閉。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/add_folder.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/add_folder.png" width="34" height="34" alt="Open folder tab"></picture> | 開啟資料夾標籤 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/highlighter.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/highlighter.png" width="34" height="34" alt="顏色色塊"></picture> | 螢光筆顏色 | 色塊顯示目前顏色；點選後可選預設色或自訂顏色。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/cache.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/cache.png" width="34" height="34" alt="垃圾桶"></picture> | 清除 Word 快取 | 刪除共用快取與轉檔結果，保留直接搜尋結果；任一工作或轉檔期間停用。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/export_pdf.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/export_pdf.png" width="34" height="34" alt="匯出 Word PDF"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/export_pdf_disabled.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/export_pdf_disabled.png" width="34" height="34" alt="停用 Word PDF 匯出"></picture> | 將 Word 檔匯出為 PDF | Word 在左上、PDF 在右下交疊，箭頭從 Word 下緣向下，再轉直角向右指向 PDF；勾選檔案與輸出資料夾，沿用快取或轉檔後匯出。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/more.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/more.png" width="34" height="34" alt="設定面板"></picture> | 設定（…） | 展開檔案管理員整合、語言與配色工具；底部顯示目前版本。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/context_menu.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/context_menu.png" width="34" height="34" alt="檔案管理員整合"></picture> | 檔案管理員整合 | 切換檔案總管右鍵選單／Finder 快速動作；已註冊時顯示啟用底色。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/language_system.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/language_system.png" width="34" height="34" alt="系統語言"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/language_zh.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/language_zh.png" width="34" height="34" alt="中文"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/language_en.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/language_en.png" width="34" height="34" alt="英文"></picture> | 語言 | 循環切換跟隨系統 → 繁體中文 → English。 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/theme_system.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/theme_system.png" width="34" height="34" alt="系統配色"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/sun.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/sun.png" width="34" height="34" alt="淺色"></picture> <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/moon.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/moon.png" width="34" height="34" alt="深色"></picture> | 配色 | 循環切換跟隨系統 → 淺色 → 深色。 |

將滑鼠停留在圖示上即可查看功能說明。搜尋、顏色設定與預覽按鈕如下：

| 圖示 | Tooltip／功能 |
| --- | --- |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/browse.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/browse.png" width="34" height="34" alt="瀏覽…"></picture> | 瀏覽… |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/search.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/search.png" width="34" height="34" alt="搜尋"></picture> | 搜尋 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/cancel.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/cancel.png" width="34" height="34" alt="取消"></picture> | 搜尋按鈕於工作中改為取消 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/help.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/help.png" width="34" height="34" alt="搜尋樣式說明"></picture> | 搜尋樣式說明 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/custom_color.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/custom_color.png" width="34" height="34" alt="自訂顏色…"></picture> | 自訂顏色… |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/previous_page.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/previous_page.png" width="34" height="34" alt="上一頁"></picture> | 上一頁 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/next_page.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/next_page.png" width="34" height="34" alt="下一頁"></picture> | 下一頁 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/zoom_out.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/zoom_out.png" width="34" height="34" alt="縮小"></picture> | 縮小 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/zoom_in.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/zoom_in.png" width="34" height="34" alt="放大"></picture> | 放大 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/fit_width.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/fit_width.png" width="34" height="34" alt="符合寬度"></picture> | 符合寬度 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/fit_page.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/fit_page.png" width="34" height="34" alt="符合頁面"></picture> | 符合頁面 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/trim_box.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/trim_box.png" width="34" height="34" alt="TrimBox 裁切"></picture> | 依 TrimBox 裁切預覽 |

搜尋設定會保存至下次啟動。啟動時會刪除 30 天未使用的轉換快取，若總量仍超過 500 MB，優先刪除最久未使用的項目。搜尋期間可按「取消」停止。

檔案清單與命中項目在左側上下排列，各自使用整個左側寬度；拖曳兩者之間的分隔線可調整高度。頁面預覽保留在右側。

### Word 處理方式

設定面板（「…」）提供兩個獨立的選項。**Word 處理方式**決定如何搜尋和預覽 DOCX：

| 圖示 | 模式 | 行為 |
| --- | --- | --- |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/dark/converter_auto.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/converter_auto.png" width="34" height="34" alt="自動"></picture> | 自動（預設） | 優先使用 Word，其次 LibreOffice。兩者都未安裝時，可用內建引擎直接搜尋 DOCX |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/dark/scope_word.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/v0.1.20/docs/toolbar/scope_word.png" width="34" height="34" alt="Word"></picture> | 僅 Word／LibreOffice | 使用 Word 或 LibreOffice 的版面 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/dark/converter_builtin.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/converter_builtin.png" width="34" height="34" alt="內建"></picture> | 內建 | 直接搜尋 DOCX。預覽版面可能與 Microsoft Word 不同 |

**內建 PDF 轉換品質**只在手動匯出或備援時，實際由內建引擎產生 PDF 才會生效。「僅 Word／LibreOffice」模式會停用此選項。

| 圖示 | 品質 | PDF 輸出 |
| --- | --- | --- |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/dark/converter_quality.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/converter_quality.png" width="34" height="34" alt="完整品質"></picture> | 完整品質（預設） | 解析度較高，檔案較大 |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/dark/converter_fast.png"><img src="https://raw.githubusercontent.com/codemee/rgpdf/main/docs/toolbar/converter_fast.png" width="34" height="34" alt="快速"></picture> | 快速（較低解析度） | 轉換較快，檔案較小 |

- 按鈕只在內建轉換可用時才會出現。需另外安裝選用元件：`uv tool install "rgpdf[builtin-word]"`（開發環境用 `uv sync --extra builtin-word`）。Windows 免安裝版與 macOS App 已內含，不必另外安裝（macOS 尚未驗證）。
- Windows 上使用系統內建的 WebView2（Windows 11 已內建），不需下載瀏覽器；其他平台尚未驗證。
- 轉換時，預覽區與狀態列會依序顯示「啟動轉換器」（僅第一份）、「載入文件」（每份都需要，大型文件較久）與「第 x/y 頁」進度。同一次搜尋的多份文件共用同一個轉換程序，閒置約 90 秒後自動結束。
- 各轉換方式與品質的快取分開保存，切換模式不會混用結果；技術細節見[技術文件](https://github.com/codemee/rgpdf/blob/main/docs/TECHNICAL.zh-TW.md)。
## 檔案總管與 Finder 右鍵選單

按工具列右側的「…」，再使用設定面板內的「檔案管理員整合」狀態按鈕，即可註冊／解除整合。已註冊時顯示啟用底色，各資料夾標籤同步狀態；tooltip 顯示目前可執行的動作。Windows 與 macOS 使用相同入口，其他平台停用此按鈕。

Windows：點擊此按鈕加入檔案總管右鍵選單。之後可在 PDF／Word（`.pdf`、`.doc`、`.docx`）檔案、資料夾或資料夾內空白處按右鍵，選擇「用 rgPDF 開啟」；Windows 11 可能需先選「顯示其他選項」。再按一次即可解除。資料夾空白處不要求選取項目；選取多個資料夾時，系統會逐一交給同一視窗的標籤。

macOS：先將 App 放到固定位置（建議 Applications），點擊此按鈕加入 Finder 快速動作，便可在選取的資料夾或 PDF／Word 檔案上按右鍵，於「快速動作／服務」中選擇「用 rgPDF 開啟」（Open in rgPDF）。支援同時選取多個資料夾或支援的檔案；Finder 空白處沒有對應動作。若未顯示，可在系統設定的鍵盤快捷鍵／服務中啟用，或重新登入。再按一次可移除快速動作。

兩者皆為目前使用者的選用整合，不需要管理員權限，也不會在啟動時自動安裝。若 rgPDF 已在執行，右鍵動作會將路徑交給既有視窗，開啟或切換資料夾標籤；否則啟動程式並恢復工作階段，皆不自動搜尋。程式尚在啟動時也能接收後續路徑，避免重複載入介面與 PDF 引擎。搬移或更新程式路徑後請重新註冊；macOS 請先移除再加入。也可使用命令：

```shell
rgpdf --install-context-menu
rgpdf --remove-context-menu
rgpdf "資料夾路徑" "另一個資料夾路徑"
```

右鍵開啟或直接傳入檔案路徑時，皆以該檔案所在資料夾為搜尋標的，不會自動搜尋；既有 PDF／Word 預設開啟程式不變。沒有參數時會喚回既有視窗；需要獨立視窗時使用 `rgpdf --new-window`。開發環境請使用 `uv run rgpdf ...`；免安裝版可直接執行 `rgpdf.exe` 搭配上述參數。

## 安裝最新版本

### Windows 免安裝版

從 [最新 GitHub Release](https://github.com/codemee/rgpdf/releases/latest)下載有版本編號的 `rgpdf-*-windows-x86_64.zip` 與對應 `.sha256` 檔。核對 ZIP 的 SHA-256 後，完整解壓縮並執行 `rgPDF/rgpdf.exe`；請保留相鄰的 `_internal` 資料夾，搬移時一併搬移整個 `rgPDF` 資料夾。程式直接使用這些檔案，啟動時不再解壓縮，也不另建執行環境快取；既有設定與 Word 轉換快取的儲存方式不變。執行檔目前未簽章，因此 Windows SmartScreen 可能顯示未知發布者警告。

免安裝版不需要 Python 或 uv。直接搜尋 DOCX 使用系統的 WebView2 Runtime（Windows 11 已內建，多數 Windows 10 隨 Edge 安裝）。

### macOS App（Apple Silicon）

從[最新 GitHub Release](https://github.com/codemee/rgpdf/releases/latest)下載有版本編號的 `rgpdf-*-macos-arm64.dmg` 與對應 `.sha256` 檔。先核對下載檔：

```shell
shasum -a 256 rgpdf-*-macos-arm64.dmg
```

確認輸出與 `.sha256` 檔相同後，開啟 DMG，將 `rgpdf.app` 拖曳至 Applications。這個版本適用 Apple Silicon（M 系列）Mac，不需要安裝 Python 或 uv。

App 只有 ad-hoc 簽章且未經 Apple 公證。若 macOS 阻擋首次啟動，請在 Finder 的 Applications 中按住 Control 點按 `rgpdf`、選擇「打開」，再於確認視窗選擇「打開」。

### 使用 uv 安裝

先安裝 [uv](https://docs.astral.sh/uv/)，再從 PyPI 安裝最新發布版本：

```shell
uv tool install rgpdf
```

執行程式：

```shell
rgpdf
```

更新已安裝的版本：

```shell
uv tool upgrade rgpdf
```

支援 Windows 與 macOS，所需 Python 環境由 uv 管理。

若要直接從 GitHub 安裝最新原始碼發布版本，請使用會移動的 `latest` 標籤：

```shell
uv tool install "git+https://github.com/codemee/rgpdf.git@latest"
```

## 開發

```shell
git clone https://github.com/codemee/rgpdf.git
cd rgpdf
uv sync
uv run python scripts/check.py
uv run rgpdf
```

開發時可用 `uv run python scripts/check.py tests/test_ui.py` 執行相關測試；定稿後執行不帶路徑的完整檢查。程式、測試、相依套件或執行環境未變時，完整通過結果可重用；只改版本與文件仍會檢查版本一致性。`--force` 可強制重跑。

工具列圖示修改後，使用 `uv run python scripts/generate_toolbar_icons.py` 更新 README 圖片。

架構、匹配語意、並行處理與發布方式請參閱[技術細節](https://github.com/codemee/rgpdf/blob/v0.1.20/docs/TECHNICAL.zh-TW.md)，版本歷程請參閱[變更紀錄](https://github.com/codemee/rgpdf/blob/v0.1.20/CHANGELOG.zh-TW.md)。

更新上游 DOCX 渲染器時，請依[快照重建與驗證流程](https://github.com/codemee/rgpdf/blob/main/docs/TECHNICAL.zh-TW.md#更新內附的-docx-渲染器)操作。

## 發布版本

[GitHub Releases](https://github.com/codemee/rgpdf/releases/latest) 提供 Windows 資料夾 ZIP、macOS App、SHA-256 檢查碼與對應原始碼；Python 套件可從 PyPI 安裝。`latest` Git 標籤指向最新發布版本的原始碼。

發布流程與維護說明請參閱[技術細節](https://github.com/codemee/rgpdf/blob/v0.1.20/docs/TECHNICAL.zh-TW.md#發布流程)。

## 授權

rgPDF 依 [GNU Affero General Public License version 3](https://github.com/codemee/rgpdf/blob/v0.1.20/LICENSE) 授權。你可以依該授權條款使用、研究、修改及重新散布本程式；散布執行檔時，必須同時提供該版本的完整對應原始碼。

本程式依 AGPLv3 使用 PyMuPDF/MuPDF，並依 LGPLv3 使用 PySide6/Qt。詳見[第三方授權聲明](https://github.com/codemee/rgpdf/blob/v0.1.20/THIRD-PARTY-NOTICES.md)與[發布授權檢查清單](https://github.com/codemee/rgpdf/blob/v0.1.20/docs/RELEASING.zh-TW.md)。
