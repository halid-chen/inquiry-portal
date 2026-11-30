"""讓每個 Claude Code session 都遵守「隨時可在新電腦、新帳號重建」的原則。
寫入 ~/.claude/CLAUDE.md（使用者層級，所有本機 session 都會讀到），用標記包住，可重複執行、可移除。"""
import re

from .config import HOME

BEGIN = "<!-- backupapp:portability:begin -->"
END = "<!-- backupapp:portability:end -->"

RULES = """## 可攜與可重建原則（由備份管理 App 維護）

我的所有工作都必須能在「另一台電腦 + 個人 Claude / GitHub / Cloudflare 帳號」上完整重建。每個 session 請遵守：

1. **成果一律進 GitHub**：程式碼、設定、文件都要 commit 並 push，不留只存在本機或雲端容器裡的成果。結束前提醒我還沒 push 的變更。
2. **Secret 只記名稱、不記值**：絕不把 token、密碼寫進程式碼或 repo。新增或改用 secret 時，在專案的 `SECRETS.md` 記下名稱、用途、存放位置（例如「1Password：XXX」）。
3. **基礎設施寫成檔案**：Cloudflare 資源（Workers、D1、KV、R2、路由、cron）用 `wrangler.toml` 或腳本定義並放進 repo，不要只在 Dashboard 手動設定。
4. **背景知識寫下來**：重要決策、架構、帳號與服務對應關係，寫進專案的 `CLAUDE.md` 或 `docs/`，讓新帳號的 Claude 讀完就能接手。
5. **從零可建置**：README 要有從乾淨電腦開始的安裝、建置、部署步驟；依賴版本要鎖定（lockfile）。
6. **不綁定這台電腦**：不寫死絕對路徑或本機使用者名稱；跨 Mac / Windows 都能執行。
7. **資料庫變更可重播**：D1 等資料庫的 schema 變更用 migration 檔案管理並 commit。
"""


def path():
    return HOME / ".claude" / "CLAUDE.md"


def installed():
    p = path()
    return p.exists() and BEGIN in p.read_text("utf-8", "replace")


def install():
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    text = p.read_text("utf-8", "replace") if p.exists() else ""
    block = f"{BEGIN}\n{RULES}{END}"
    if BEGIN in text:
        text = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    else:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + block + "\n"
    p.write_text(text, "utf-8")
    return str(p)


def uninstall():
    p = path()
    if p.exists():
        t = p.read_text("utf-8", "replace")
        p.write_text(re.sub(r"\n*" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", "\n", t, flags=re.S), "utf-8")
