"""容量估算：實際查詢各來源目前的資料量，推算建議硬碟大小。"""
import json
import subprocess

import requests

from . import secrets
from .config import HOME, dir_size, human, load_config, which
from .sources import CF, r2_env

DISK_SIZES_GB = [256, 500, 1000, 2000, 4000, 8000]


def _github(cfg):
    g = cfg["sources"]["github"]
    tok = secrets.get("github_token")
    if not tok:
        return None, "未設定 GitHub token"
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    repos, url = {}, "https://api.github.com/user/repos?per_page=100&affiliation=owner,organization_member"
    while url:
        r = s.get(url, timeout=60)
        r.raise_for_status()
        for repo in r.json():
            repos[repo["full_name"]] = repo
        url = r.links.get("next", {}).get("url")
    for org in g.get("orgs", []):
        url = f"https://api.github.com/orgs/{org}/repos?per_page=100&type=all"
        while url:
            r = s.get(url, timeout=60)
            r.raise_for_status()
            for repo in r.json():
                repos[repo["full_name"]] = repo
            url = r.links.get("next", {}).get("url")
    code = sum(r["size"] for r in repos.values()) * 1024       # API 的 size 單位是 KB
    assets = 0
    for name in list(repos)[:300]:                              # releases 附件
        r = s.get(f"https://api.github.com/repos/{name}/releases?per_page=100", timeout=60)
        if r.ok:
            assets += sum(a["size"] for rel in r.json() for a in rel.get("assets", []))
    meta = len(repos) * 2 * 1024 * 1024                         # issues/PR/wiki 估每 repo 約 2MB
    return code + assets + meta, f"{len(repos)} 個 repo（程式碼 {human(code)}、Release 附件 {human(assets)}）"


def _cloudflare(cfg):
    c = cfg["sources"]["cloudflare"]
    tok, acct = secrets.get("cloudflare_token"), c.get("account_id")
    if not (tok and acct):
        return None, "未設定 Cloudflare"
    cf, A = CF(tok), f"/accounts/{acct}"
    parts, total = [], 0
    try:
        dbs = cf.pages(f"{A}/d1/database", per_page=100)
        d1 = sum(db.get("file_size") or 0 for db in dbs)
        total += d1
        parts.append(f"D1 {len(dbs)} 個 {human(d1)}")
    except Exception as e:
        parts.append(f"D1 無法查詢（{e.__class__.__name__}）")
    env = r2_env(acct)
    rclone = which("rclone")
    if env and rclone:
        try:
            buckets = (cf.get(f"{A}/r2/buckets")["result"] or {}).get("buckets", [])
            r2 = 0
            for b in buckets:
                p = subprocess.run([rclone, "size", "--json", f"r2:{b['name']}"], env=env,
                                   capture_output=True, text=True, timeout=1800)
                r2 += json.loads(p.stdout or "{}").get("bytes", 0)
            total += r2
            parts.append(f"R2 {len(buckets)} 個 {human(r2)}")
        except Exception as e:
            parts.append(f"R2 無法查詢（{e.__class__.__name__}）")
    else:
        parts.append("R2 未設定 key，未計入")
    total += 50 * 1024 * 1024                                    # KV / DNS / Workers 通常很小，抓 50MB
    return total, "、".join(parts)


def estimate():
    cfg = load_config()
    rows = []

    def add(name, fn):
        try:
            size, note = fn()
        except Exception as e:
            size, note = None, f"查詢失敗：{e}"
        rows.append({"source": name, "bytes": size, "human": human(size) if size is not None else "—", "note": note})

    add("Claude Code（本機）", lambda: (dir_size(HOME / ".claude"), "~/.claude"))
    rows.append({"source": "claude.ai 對話匯出", "bytes": 2 * 1024 ** 3, "human": "約 2 GB（預留）",
                 "note": "手動匯出，Team 全組織通常數百 MB～數 GB"})
    add("GitHub", lambda: _github(cfg))
    add("Cloudflare", lambda: _cloudflare(cfg))

    current = sum(r["bytes"] or 0 for r in rows)
    # restic 去重 + 壓縮後，多版本保存額外約 30–50%；再預留 2 年成長（×2）與 20% 空間餘裕
    need = current * 1.5 * 2 / 0.8
    rec = next((s for s in DISK_SIZES_GB if s * 1e9 >= need), DISK_SIZES_GB[-1])
    return {
        "rows": rows,
        "current": human(current),
        "needed": human(need),
        "recommended": f"{rec // 1000} TB" if rec >= 1000 else f"{rec} GB",
        "unknown": [r["source"] for r in rows if r["bytes"] is None],
        "formula": "目前資料量 × 1.5（多版本）× 2（兩年成長）÷ 0.8（保留 20% 空間）",
    }
