---
name: gas-deploy
description: Use when a change to any Google Apps Script source in this repo (00_入口網站, 01_詢報價系統, 02_海運系統, 03_外務系統, 04_物流知識庫) must reach the live web app, or when clasp reports invalid_grant / invalid_rapt, or when a deploy appears to have created a new exec URL instead of updating the existing one.
---

# GAS 專案部署(clasp)

本 repo 有 6 個獨立的 Google Apps Script 網頁應用程式。改完原始碼**不會自動生效**——必須 `clasp push`(上傳原始碼)再 `clasp deploy -i`(更新正式網址指向的版本)兩步都做,使用者才看得到。

## 最重要的規則：線上版本是唯一正本

過去多次發生「不同 session 從不同副本推送,把線上正確版本蓋掉」(最近一次:2026/10/28 海運 v623 從舊本機推上去,蓋掉了當天的權限重整,v625 才補回)。所以:

1. **改程式前、push 前都先跑比對**(在 `G:\我的雲端硬碟\Claude` 執行):
   ```powershell
   powershell -ExecutionPolicy Bypass -File 90_工具\gas-check.ps1 02_海運系統   # 或 all
   ```
   它會拉線上 HEAD 跟 git 最後一次 commit 比。**結束碼 1 = 有人推上線卻沒 commit,禁止 push**:先用線上版本更新本機(拉到暫存資料夾、`.js` 改名 `.gs` 覆蓋回來)、commit,再改程式。
2. **只從 `G:\我的雲端硬碟\Claude\0X_…` 推送**。不要從 `%TEMP%`、worktree、舊副本推;要用暫存資料夾中轉時,改完必須先複製回主資料夾並 commit。
3. **部署後立刻 commit**,commit 完再跑一次 `gas-check.ps1`,要顯示「一致」才算完成。

## 六個專案對照表(2026/10/29 核對)

| 資料夾 | 系統 | scriptId | 正式 deployment(版本) |
|---|---|---|---|
| `00_入口網站/` | 系統入口 | `1WPFOo511zduZQeW000uqCSasQ4Wcxql_inx17brcyUzERKh-YcSdJyK1` | `AKfycbycLTFx…`(@43) |
| `01_詢報價系統/` | 詢報價系統 | `1QQtBDhb9bOMvzn5SPxGSuRhIhCptBrJpHiXVk_VJ5yGl8raTkrzkh8IJ` | `AKfycbxPCL6v_HYJKAk6IpzetTQ00suVYmT1mDpnSUh80xbFEc_ejc3uU814s3EgAIBfr0w7tA`(@318) |
| `02_海運系統/` | 海運追蹤/裝載 | `1bElVMBrLVxOqtmmObu0ywcq078UZmOwsxG437YlwuVqEwnNZmVLD5jL8` | `AKfycbzhfnc…`、`AKfycbwmFcOy…`,另有兩個輪詢端點,見下方 |
| `03_外務系統/` | 外務(派遣/取件) | `1kQ7WsifNzH3ZZ56w3JjwKnZzv3_OUV2azW9qnC7qcl-u2-Pdvq9a9Zno` | 兩個部署,存取權不同,見下方 |
| `04_物流知識庫/` | 物流知識庫 | `1TjNqRfsu-0M2JJn8fjGhXCRXz7rAikNsLeCq0VTpVd77f-kNVni-md1K` | `AKfycbw79PiE0ji99XGYqMfTx1dxDp9As5LNWJN98OaCmoe6l5M4PkVB6X42F9cTOH01deNe`(@2) |
| `05_OP月報表/` | OP月報表(2026/10/29 從外務拆出) | `1MSgOBJb_gDKshKcmGq5Xf5QE9OMfaL86H6OZHOT2bUk0Jrl8TTc0nPsQ` | `AKfycbxuU0Tgyp1Wdqs2I4Fl_7wBsyNQrzu7xncYYtw1j2A53DzdrMQZlkraoFp1tIvvRfdB`(@1),manifest `DOMAIN` |
| `06_訂單報表分析/` | 訂單報表(2026/11/05 新增;程式在 `系統/` 子資料夾,`.clasp.json` 用 rootDir) | `1bsoJixt3xtHUWNZwoFOFg7sdXkjniMtU_RAljmirk3sVk-OPeCEA7aeH` | `AKfycbxA3MVcypb6ujG9EIItyUHsqDkVOnaPb-33iCmfrr-RPmdaGTCr_5rRFL9a953P4S3I`(@7),manifest `DOMAIN`;入口網站卡片僅 halid 可見 |
| `08_物流戰略地圖/` | 物流資源戰略地圖（2026/12/01 從 claude.ai artifact 搬來；`index.html` 由 `tools/build.py` 從 `src/` 產生） | `1eMzh1Lv0S5-SvjyEpKV4rBmD1v3PrnzzgvtLLILGrPOrfAUpZtZMBbwj` | `AKfycbwb6896danoBQhD1obDeRLv4xT_ExT5n6IzTng3cnn71PraSMj6iUAhzPvlJfOGB8-s_w`(@7),manifest `DOMAIN`;權限名單在 `Code.gs` 的 `ACCESS` |

完整 deploymentId 用 `clasp deployments` 查(`@HEAD` 那筆是測試用,不是正式的)。入口網站的卡片一律用 `https://script.google.com/a/macros/goodmaji.com/s/<id>/exec`;`/macros/s/` 格式在瀏覽器同時登入多個 Google 帳號時會打不開。

詢報價系統原本在 `C:\Users\Halid\Projects\gas\`,2026/10/29 已併入 `01_詢報價系統/`(含 `tests/`、`docs/`),舊資料夾移到 `_待刪/Projects_gas`。git 實體在 `C:\Users\Halid\git-repos\OP-warehouse.git`,不在 Drive,所以 Drive 注入 `desktop.ini` 不會再弄壞 `.git`。

## 檔名規則

- 本機程式檔一律 `.gs`(`clasp pull` 拉下來是 `.js`,覆蓋回本機時要改名)。海運的 `.claspignore` 排除所有 `*.js`,詢報價的測試直接讀 `FSC.gs`,所以不能留 `.js` 版本。
- 外務主檔本機叫 `程式碼.gs`,與線上 `程式碼` 同名,可以直接在資料夾內 push。**不要改回 `Code.gs`**,否則線上會多一個 `Code`,和 `程式碼` 重複宣告。

## 標準流程

```powershell
cd "G:\我的雲端硬碟\Claude\02_海運系統"
powershell -ExecutionPolicy Bypass -File ..\90_工具\gas-check.ps1 02_海運系統   # 0 才能繼續
clasp push -f
clasp version "v99: 這次改了什麼"          # 記下版本號 N
clasp deploy -i "<deploymentId>" -V N -d "v99: 這次改了什麼"
```

1. **確認登入**:`clasp show-authorized-user` → 應顯示 `halid@goodmaji.com`
2. **跑比對**:`gas-check.ps1`,見上方
3. **先跑測試**(詢報價改到前端計價/解析函式時):`npm test`(在 `01_詢報價系統/`)。2026/10/29 時已有 15 個測試檔和線上程式不同步而失敗,這是既有狀態;要看的是「改動前後有沒有新增失敗」
4. **`clasp push -f`**、**`clasp version`**、**`clasp deploy -i <id> -V N`**:用既有 deploymentId 才會保留原網址
5. **更新文件 + commit**:改該專案的 `部署說明.md`(版本號、改了什麼、**為什麼**),`git add -A <資料夾> && git commit`,再跑一次 `gas-check.ps1` 確認一致

`clasp deploy` 會套用**該版本** `appsscript.json` 的 `webapp.access`,所以版本的 manifest 必須符合該部署需要的存取權。用 PowerShell 改 `appsscript.json` 時必須寫成無 BOM 的 UTF-8(`[IO.File]::WriteAllText($p, $t, (New-Object Text.UTF8Encoding $false))`),`Set-Content -Encoding utf8` 會加 BOM,clasp 會報 `Invalid manifest file`。

PowerShell 下寫多行 commit message 要用單引號 here-string,結尾 `'@` 必須頂在第 0 欄。

## 權限現況(2026/10/28 權限重整)

所有系統只開放 @goodmaji.com 帳號;除了 halid 以外一律唯讀(詢報價維持原本的權限設定)。程式裡的守門:
- 海運 `Auth.js`:`getCaps_` 讓非 halid 拿 `readonlyCaps_()`,寫入 API 都呼叫 `requireWrite_()`;航次成本「讀取」走 `requireVoyageCostView_`(只看 `VOYAGE_COST_USERS` 名單),「寫入」走 `requireVoyageCostAccess_`。新增 API 時照這個模式加守門。
- 外務 `程式碼.gs`:`requireAdminWrite_()`、`READONLY_ROLE='唯讀'`。
- 知識庫 `Code.gs`:`assertCanWrite_()`。
- OP月報表 `程式碼.gs`:**不套用上面的「一律唯讀」**。權限只看後台試算表「OP月報表_後台」(`Claude/OP月報表_後台資料/`,僅 halid 可開)的「權限設定」分頁:`檢視`/`編輯`,未列名一律擋下(月報含部門薪資)。月度設定也存在這份後台;出車紀錄、保修、袋子庫存唯讀自外務試算表。外務改了出車紀錄欄位或 `VEHICLES` 時,這裡要一起改。

## 海運系統部署對照

| 部署 | 用途 | 版本規則 |
|---|---|---|
| `AKfycbzhfnc…` | 使用者網址(入口網站卡片) | 每次都要部署 |
| `AKfycbwmFcOy…` | 第二部署(部署說明稱「Log 記錄用」) | 與上一個同版 |
| `AKfycbzCDT0g…` | 海關輪詢 `customs-poll/poll.js`(排程「海關貨態查詢」),匿名呼叫 | **固定 @448,不可升版** |
| `AKfycbxonXh0…` | 海關輪詢 `Projects/customs-poll/customs_poll.mjs`(排程「GoodmajiCustomsPoll」),匿名呼叫 | **固定 @448,不可升版** |

**為什麼輪詢端點不能升版**:現行 manifest 是 `DOMAIN`,輪詢腳本是匿名 fetch,升版後端點回 Google 登入頁,腳本拿不到 JSON 就整輪跳過(2026/10/21 實際發生過,已回滾)。

## 外務系統的兩個部署

| 部署 | 用途 | manifest `webapp.access` |
|---|---|---|
| `AKfycbzqihvm86M6tZn9fkTmiOUz4uSM4x4LNu1-dt2kDGJV9MhnDsgZq2jOzAkAhQ4b_g1d` | 入口網站卡片(取派派遣、取件紀錄;舊 `?page=monthly` 只剩搬家頁) | `DOMAIN` |
| `AKfycbyaNu-lywkL6YuIZEycaZ56FNi3rrn5tWr0T0pa0n8qnueDTcbracHXwLci9Ec6E7t9` | LINE webhook、QR code | **必須 `ANYONE_ANONYMOUS`**,否則 LINE 的 POST 會收到 401/登入頁 |

本機 `appsscript.json` 保持 `ANYONE_ANONYMOUS`。部署卡片版本時:暫時改成 `DOMAIN` → push → version → deploy 卡片部署 → 改回 `ANYONE_ANONYMOUS` → push → version → deploy LINE 部署。兩個部署的程式碼必須相同,只有 manifest 不同。

## 出錯時查這裡

| 症狀 | 原因 / 處理 |
|---|---|
| `invalid_grant` / `invalid_rapt` | Workspace 帳號 token 到期(不是密碼錯)。跑 `clasp login`,把印出的 OAuth 網址交給使用者自己在瀏覽器完成授權——**授權畫面不要代點** |
| 部署完使用者說「網址開起來還是舊的」 | `deploy` 漏了 `-i`,等於另開了一個新部署。用 `clasp deployments` 找出正式那筆重跑 |
| 遠端出現重複函式 / `已宣告` 錯誤 | 本機檔名跟遠端不一致,同一份程式被推成兩個檔。見「檔名規則」 |
| 功能或權限設定「突然不見」 | 有人從舊副本推送。`gas-check.ps1` 找出差異,用 `git log` 找回遺失的修改,三方合併(`git merge-file`)後重新部署 |
| clasp 在長路徑下失敗 | 改在 `$env:TEMP` 下的短路徑操作,完成後複製回主資料夾 |

## 部署前後的自我檢查

- 動 Sheet 表頭或既有欄位結構?**欄位一律往尾端加**,不要插在中間。
- 要驗證後端函式回傳值?優先在 Apps Script 編輯器寫暫時函式直接執行看「執行記錄」,驗完把暫時函式和測試資料清掉。
- 要把中文寫進既有分頁?用 `setValues()` 從程式常數寫入,不要用瀏覽器剪貼簿貼上。
- 部署完成的判定標準:`clasp deployments` 裡正式那筆的 `@版本號` 已更新,而且 commit 後 `gas-check.ps1` 顯示一致。
