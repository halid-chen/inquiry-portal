"""從還原出來的備份資料夾，把資料推回（可能是全新的）個人帳號。

安全原則：
- 預設只「預覽」，加上 apply=True 才會真的寫入。
- 目標已有同名資源時一律跳過、不覆蓋，並在紀錄裡列出。
"""
import base64
import json
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import requests

from . import secrets
from .config import HOME, LOG_DIR, ensure_dirs, read_json, tool_env, which
from .sources import CF


class Logger:
    def __init__(self, name):
        ensure_dirs()
        self.f = open(LOG_DIR / name, "w", encoding="utf-8")

    def __call__(self, msg):
        line = f"[{datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()


def find_root(restored):
    """restic 還原時會保留原始完整路徑，這裡找出含 manifest.json 的那一層。"""
    restored = Path(restored)
    if (restored / "manifest.json").exists():
        return restored
    for m in sorted(restored.rglob("manifest.json"), key=lambda p: len(p.parts)):
        if (m.parent / "claude").exists() or (m.parent / "github").exists() or (m.parent / "cloudflare").exists():
            return m.parent
    raise RuntimeError(f"在 {restored} 裡找不到備份內容（manifest.json），請先在「備份版本」還原一個版本")


# ================================================================ Claude
def _enc(path):
    """Claude Code 把專案路徑轉成資料夾名稱：非英數字元換成 '-'。"""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def claude(root, apply, log, remap=True):
    src = root / "claude" / "claude-code"
    if not src.exists():
        raise RuntimeError("備份裡沒有 Claude Code 資料")
    dst = HOME / ".claude"
    old_home = (read_json(root / "manifest.json", {}) or {}).get("home")
    log(f"來源：{src}")
    log(f"目標：{dst}" + ("（已存在，會先整個改名保留）" if dst.exists() else ""))
    remaps = []
    if remap and old_home and _enc(old_home) != _enc(HOME):
        a, b = _enc(old_home), _enc(HOME)
        for p in (src / "projects").glob("*") if (src / "projects").exists() else []:
            if p.name.startswith(a):
                remaps.append((p.name, b + p.name[len(a):]))
        log(f"舊電腦家目錄 {old_home} → 這台 {HOME}：{len(remaps)} 個專案的 session 資料夾會改名，"
            f"讓 `claude --resume` 在相同相對路徑的專案下找得到")
        log("  ⚠️ 專案必須放在新電腦家目錄底下相同的相對位置（例如 ~/code/inquiry-portal）")
    if not apply:
        log("（預覽模式，未做任何變更）")
        return
    if dst.exists():
        bak = dst.with_name(f".claude.before-restore-{datetime.now():%Y%m%d-%H%M%S}")
        dst.rename(bak)
        log(f"原本的 ~/.claude 已改名為 {bak}")
    shutil.copytree(src, dst, symlinks=True)
    for old, new in remaps:
        if not (dst / "projects" / new).exists():
            (dst / "projects" / old).rename(dst / "projects" / new)
    if (root / "claude" / "claude.json").exists() and not (HOME / ".claude.json").exists():
        shutil.copy2(root / "claude" / "claude.json", HOME / ".claude.json")
    from . import rules
    rules.install()
    log("已重新套用可攜原則到 ~/.claude/CLAUDE.md")
    log("✅ 完成。請執行 `claude` 用新帳號登入；MCP 與 connector 需要重新授權。")
    log("   claude.ai 的舊對話無法匯入新帳號：請把 claude/context/ 的摘要放進新帳號的 Project 知識庫。")


# ================================================================ 密鑰
def import_secrets(root, apply, log):
    vault = read_json(root / "_secrets.json")
    if not vault:
        raise RuntimeError("這個備份版本沒有包含密鑰（設定裡的「把 token 一起加密備份」沒有開）")
    for k, v in vault.items():
        log(f"{'匯入' if apply else '將匯入'}：{secrets.NAMES.get(k, k)}" + ("" if v else "（空值，略過）"))
        if apply and v:
            secrets.set(k, v)
    if apply:
        log("✅ 完成。這些是舊環境的唯讀備份 token；若懷疑外洩，請到各平台撤銷並重建。")


# ================================================================ GitHub
def github(root, apply, log, owner):
    token = secrets.get("restore_github_token")
    if not token:
        raise RuntimeError("請先在「密鑰」設定【還原用】目標 GitHub token（需 repo 建立與寫入權限）")
    if not owner:
        raise RuntimeError("請填入目標 GitHub 帳號或 organization")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    me = s.get("https://api.github.com/user", timeout=30)
    me.raise_for_status()
    is_org = me.json()["login"].lower() != owner.lower()
    git = which("git")
    if not git:
        raise RuntimeError("找不到 git")
    auth = "Authorization: Basic " + base64.b64encode(f"x-access-token:{token}".encode()).decode()
    repos = sorted(p for p in (root / "github").glob("*/repositories/*") if p.is_dir())
    if not repos:
        raise RuntimeError("備份裡沒有 GitHub repo")
    log(f"目標：github.com/{owner}（{'organization' if is_org else '個人帳號'}），共 {len(repos)} 個 repo")
    done = skipped = failed = 0
    for rp in repos:
        name = rp.name
        bare = rp / "repository"
        if not bare.exists():
            log(f"  {name}：備份中沒有程式碼，略過")
            skipped += 1
            continue
        r = s.get(f"https://api.github.com/repos/{owner}/{name}", timeout=30)
        if r.status_code == 200 and r.json().get("size", 0) > 0:
            log(f"  {name}：目標已有內容，略過（不覆蓋）")
            skipped += 1
            continue
        log(f"  {name}：{'建立並推送' if apply else '將建立（私人）並推送所有分支與 tag'}")
        if not apply:
            continue
        try:
            if r.status_code == 404:
                url = f"https://api.github.com/orgs/{owner}/repos" if is_org else "https://api.github.com/user/repos"
                c = s.post(url, json={"name": name, "private": True, "has_wiki": True}, timeout=30)
                c.raise_for_status()
                time.sleep(1)
            remote = f"https://github.com/{owner}/{name}.git"
            p = subprocess.run([git, "-c", f"http.extraHeader={auth}", "push", "--mirror", remote], cwd=bare,
                               env=tool_env(), capture_output=True, text=True)
            if p.returncode != 0:
                raise RuntimeError(p.stderr.strip()[-300:])
            if which("git-lfs"):
                subprocess.run([git, "-c", f"http.extraHeader={auth}", "lfs", "push", "--all", remote], cwd=bare,
                               env=tool_env(), capture_output=True)
            wiki = rp / "wiki"
            if wiki.exists():
                w = subprocess.run([git, "-c", f"http.extraHeader={auth}", "push", "--mirror",
                                    f"https://github.com/{owner}/{name}.wiki.git"], cwd=wiki, env=tool_env(),
                                   capture_output=True, text=True)
                if w.returncode != 0:
                    log("    ⚠️ wiki 推送失敗：請先在網頁上建立第一頁 wiki，再重新執行")
            done += 1
        except Exception as e:
            failed += 1
            log(f"    ❌ {e}")
    log(f"結果：完成 {done}、略過 {skipped}、失敗 {failed}")
    log("註：issues / PR / 留言 / releases 以 JSON 保存在備份中（github/*/repositories/*/issues 等），"
        "GitHub 無法原樣匯入，作為封存資料保留。Actions secrets 需依密碼管理器重新設定。")


# ================================================================ Cloudflare
def cloudflare(root, apply, log, account):
    token = secrets.get("restore_cloudflare_token")
    if not token:
        raise RuntimeError("請先在「密鑰」設定【還原用】目標 Cloudflare token（需 D1/KV/R2/DNS 編輯權限）")
    if not account:
        raise RuntimeError("請填入目標 Cloudflare Account ID")
    d = root / "cloudflare"
    if not d.exists():
        raise RuntimeError("備份裡沒有 Cloudflare 資料")
    cf, A = CF(token), f"/accounts/{account}"

    def post(path, **kw):
        r = cf.s.post(CF.BASE + path, timeout=300, **kw)
        if not r.ok:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        return r.json()

    def put(path, **kw):
        r = cf.s.put(CF.BASE + path, timeout=300, **kw)
        if not r.ok:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        return r.json()

    mode = "" if apply else "（預覽）"
    log(f"目標 Cloudflare 帳號：{account} {mode}")

    # ---- D1
    dbs = read_json(d / "d1/_list.json", []) or []
    if dbs:
        log(f"--- D1：{len(dbs)} 個")
        existing = {x["name"] for x in cf.pages(f"{A}/d1/database", per_page=100)}
        env = tool_env()
        env.update(CLOUDFLARE_API_TOKEN=token, CLOUDFLARE_ACCOUNT_ID=account, CI="1")
        for db in dbs:
            sql = d / "d1" / f"{db['name']}.sql"
            if db["name"] in existing:
                log(f"  {db['name']}：目標已存在，略過")
                continue
            if not sql.exists():
                log(f"  {db['name']}：備份中沒有 SQL 檔，略過")
                continue
            log(f"  {db['name']}：建立並匯入 {sql.stat().st_size // 1024} KB")
            if apply:
                try:
                    post(f"{A}/d1/database", json={"name": db["name"]})
                    p = subprocess.run([which("wrangler"), "d1", "execute", db["name"], "--remote", "--file", str(sql)],
                                       env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
                    if p.returncode != 0:
                        raise RuntimeError(p.stderr.strip()[-300:])
                except Exception as e:
                    log(f"    ❌ {e}")
        log("  ⚠️ D1 的新 database_id 與舊的不同，請更新各專案 wrangler.toml 的 database_id")

    # ---- KV
    nss = read_json(d / "kv/_namespaces.json", []) or []
    if nss:
        log(f"--- KV：{len(nss)} 個 namespace")
        existing = {x["title"]: x["id"] for x in cf.pages(f"{A}/storage/kv/namespaces", per_page=100)}
        for ns in nss:
            keys = read_json(d / "kv" / ns["id"] / "keys.json", []) or []
            if ns["title"] in existing:
                log(f"  {ns['title']}：目標已存在，略過")
                continue
            log(f"  {ns['title']}：建立並寫入 {len(keys)} 筆")
            if not apply:
                continue
            try:
                new_id = post(f"{A}/storage/kv/namespaces", json={"title": ns["title"]})["result"]["id"]
                batch, size = [], 0
                for i, k in enumerate(keys):
                    from urllib.parse import quote
                    f = d / "kv" / ns["id"] / "values" / quote(k["name"], safe="")[:200]
                    if not f.exists():
                        continue
                    item = {"key": k["name"], "value": base64.b64encode(f.read_bytes()).decode(), "base64": True}
                    if k.get("expiration"):
                        item["expiration"] = k["expiration"]
                    if k.get("metadata") is not None:
                        item["metadata"] = k["metadata"]
                    batch.append(item)
                    size += len(item["value"])
                    if len(batch) >= 1000 or size > 50_000_000 or i == len(keys) - 1:
                        put(f"{A}/storage/kv/namespaces/{new_id}/bulk", json=batch)
                        batch, size = [], 0
                if batch:
                    put(f"{A}/storage/kv/namespaces/{new_id}/bulk", json=batch)
                log(f"    新 namespace id：{new_id}（請更新 wrangler.toml）")
            except Exception as e:
                log(f"    ❌ {e}")

    # ---- DNS
    zones = read_json(d / "dns/_zones.json", []) or []
    if zones:
        log(f"--- DNS：{len(zones)} 個網域")
        existing = {z["name"] for z in cf.pages("/zones", per_page=50, **{"account.id": account})}
        for z in zones:
            f = d / "dns" / f"{z['name']}.txt"
            if z["name"] in existing:
                log(f"  {z['name']}：目標帳號已有此網域，略過（避免重複紀錄）")
                continue
            log(f"  {z['name']}：新增網域並匯入 DNS 紀錄")
            if not apply:
                continue
            try:
                zid = post("/zones", json={"name": z["name"], "account": {"id": account}, "type": "full"})["result"]
                post(f"/zones/{zid['id']}/dns_records/import", files={"file": (f.name, f.read_bytes())})
                log(f"    ⚠️ 請到網域註冊商把 NS 改成：{', '.join(zid.get('name_servers', []))}")
            except Exception as e:
                log(f"    ❌ {e}")

    # ---- R2
    buckets = ((read_json(d / "_r2_buckets.json", {}) or {}).get("result") or {}).get("buckets", [])
    local = root.parent / "cloudflare-r2" if not (root / "cloudflare-r2").exists() else root / "cloudflare-r2"
    if buckets:
        log(f"--- R2：{len(buckets)} 個 bucket")
        rk, rs = secrets.get("restore_r2_access_key"), secrets.get("restore_r2_secret_key")
        existing = {b["name"] for b in (cf.get(f"{A}/r2/buckets")["result"] or {}).get("buckets", [])}
        for b in buckets:
            src = local / b["name"]
            log(f"  {b['name']}：{'已存在，僅補上傳缺少的檔案' if b['name'] in existing else '建立並上傳'}")
            if not apply:
                continue
            if not (rk and rs):
                log("    ❌ 請先設定【還原用】目標 R2 Access Key")
                break
            try:
                if b["name"] not in existing:
                    post(f"{A}/r2/buckets", json={"name": b["name"]})
                env = tool_env()
                env.update({"RCLONE_CONFIG_T_TYPE": "s3", "RCLONE_CONFIG_T_PROVIDER": "Cloudflare",
                            "RCLONE_CONFIG_T_ACCESS_KEY_ID": rk, "RCLONE_CONFIG_T_SECRET_ACCESS_KEY": rs,
                            "RCLONE_CONFIG_T_ENDPOINT": f"https://{account}.r2.cloudflarestorage.com"})
                p = subprocess.run([which("rclone"), "copy", str(src), f"t:{b['name']}"], env=env,
                                   capture_output=True, text=True)
                if p.returncode != 0:
                    raise RuntimeError(p.stderr.strip()[-300:])
            except Exception as e:
                log(f"    ❌ {e}")

    # ---- 需要手動的部分
    ws = read_json(d / "workers/_list.json", []) or []
    ps = read_json(d / "pages/_list.json", []) or []
    if ws or ps:
        log("--- 需要手動（無法安全地自動重建）")
        for w in ws:
            st = read_json(d / "workers" / w["id"] / "settings.json", {}) or {}
            binds = ", ".join(f"{b.get('type')}:{b.get('name')}" for b in st.get("bindings", []))
            log(f"  Worker {w['id']}：從 GitHub repo `wrangler deploy`；綁定 {binds or '無'}")
        for p in ps:
            log(f"  Pages {p.get('name')}：在 Dashboard 重新連接 GitHub repo")
        log("  secret 值請從密碼管理器用 `wrangler secret put` 補回")
    log("✅ Cloudflare 處理完畢" if apply else "（預覽模式，未做任何變更）")


def run(task, restored, apply=False, owner="", account="", remap=True, log_name=None):
    log = Logger(log_name or f"{datetime.now():%Y%m%d-%H%M%S}-migrate-{task}.log")
    log(f"===== 還原到帳號：{task}（{'執行' if apply else '預覽'}）=====")
    try:
        root = find_root(restored)
        log(f"備份內容位置：{root}")
        m = read_json(root / "manifest.json", {}) or {}
        log(f"備份時間：{m.get('date')}，來源電腦：{m.get('host')}（{m.get('os')}）")
        {"claude": lambda: claude(root, apply, log, remap),
         "secrets": lambda: import_secrets(root, apply, log),
         "github": lambda: github(root, apply, log, owner),
         "cloudflare": lambda: cloudflare(root, apply, log, account)}[task]()
        log("===== 結束 =====")
        return 0
    except Exception as e:
        log(f"❌ {e}")
        log("===== 結束（失敗）=====")
        return 2
