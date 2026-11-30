"""各個備份來源。每個函式回傳 (summary: dict, errors: list[str])；無法進行時丟出例外。"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import requests

from . import secrets
from .config import HOME, IS_WIN, dir_size, human, tool_env, which, write_json


def _run(cmd, log, **kw):
    log("  $ " + " ".join(str(c) for c in cmd if "token" not in str(c).lower()))
    p = subprocess.run(cmd, env=kw.pop("env", tool_env()), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", **kw)
    for line in (p.stdout + p.stderr).splitlines()[-30:]:
        log("    " + line)
    return p.returncode


# ---------------------------------------------------------------- Claude
def backup_claude(cfg, staging, log):
    d = staging / "claude"
    for sub in ("exports", "context"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    src = HOME / ".claude"
    dst = d / "claude-code"
    if dst.exists():
        shutil.rmtree(dst)
    if src.exists():
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".credentials.json"), symlinks=True,
                        ignore_dangling_symlinks=True)
    else:
        log("  找不到 ~/.claude（這台電腦沒有使用 Claude Code？）")
        dst.mkdir(parents=True)
    if (HOME / ".claude.json").exists():
        shutil.copy2(HOME / ".claude.json", d / "claude.json")
    exports = sorted((d / "exports").glob("*"), key=lambda p: p.stat().st_mtime)
    return {
        "Claude Code 資料": human(dir_size(dst)),
        "claude.ai 匯出檔": f"{len(exports)} 個" + (f"（最新：{exports[-1].name}）" if exports else ""),
    }, []


# ---------------------------------------------------------------- GitHub
def backup_github(cfg, staging, log):
    gcfg = cfg["sources"]["github"]
    token = secrets.get("github_token")
    if not token or not gcfg.get("user"):
        raise RuntimeError("尚未設定 GitHub 帳號或 token")
    exe = Path(sys.executable).parent / ("github-backup.exe" if IS_WIN else "github-backup")
    exe = str(exe) if exe.exists() else which("github-backup")
    if not exe:
        raise RuntimeError("找不到 github-backup，請重新執行安裝程式")
    flag = "-f" if gcfg.get("token_type", "fine") == "fine" else "-t"
    # --bare：存成 mirror，日後可直接 git push --mirror 到新帳號
    common = ["--all", "--private", "--releases", "--assets", "--incremental", "--bare", "--lfs"]
    errors = []
    d = staging / "github"
    targets = [(gcfg["user"], False)] + [(o, True) for o in gcfg.get("orgs", []) if o]
    for name, is_org in targets:
        log(f"  GitHub: {name}")
        cmd = [exe, name, flag, token, "-o", str(d / name)] + common
        cmd += ["-O"] if is_org else ["--gists"]
        if _run(cmd, log) != 0:
            errors.append(f"GitHub {name} 備份失敗")
    repos = sum(len(list((d / n / "repositories").glob("*"))) for n, _ in targets if (d / n / "repositories").exists())
    return {"repo 數": repos, "大小": human(dir_size(d))}, errors


# ---------------------------------------------------------------- Cloudflare
class CF:
    BASE = "https://api.cloudflare.com/client/v4"

    def __init__(self, token):
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token}"

    def get(self, path, raw=False, **params):
        r = self.s.get(self.BASE + path, params=params, timeout=120)
        r.raise_for_status()
        return r.content if raw else r.json()

    def pages(self, path, **params):
        """page/per_page 分頁。"""
        page, out = 1, []
        while True:
            j = self.get(path, page=page, **params)
            out += j.get("result") or []
            info = j.get("result_info") or {}
            if page >= (info.get("total_pages") or 1):
                return out
            page += 1


def r2_env(account_id):
    key, sec = secrets.get("r2_access_key"), secrets.get("r2_secret_key")
    if not (key and sec):
        return None
    env = tool_env()
    env.update({
        "RCLONE_CONFIG_R2_TYPE": "s3", "RCLONE_CONFIG_R2_PROVIDER": "Cloudflare",
        "RCLONE_CONFIG_R2_ACCESS_KEY_ID": key, "RCLONE_CONFIG_R2_SECRET_ACCESS_KEY": sec,
        "RCLONE_CONFIG_R2_ENDPOINT": f"https://{account_id}.r2.cloudflarestorage.com",
    })
    return env


def backup_cloudflare(cfg, staging, log):
    ccfg = cfg["sources"]["cloudflare"]
    token, acct = secrets.get("cloudflare_token"), ccfg.get("account_id")
    if not token or not acct:
        raise RuntimeError("尚未設定 Cloudflare 帳號 ID 或 token")
    svc = ccfg.get("services", {})
    cf, A = CF(token), f"/accounts/{acct}"
    d = staging / "cloudflare"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    summary, errors = {}, []

    def step(name, fn):
        try:
            fn()
        except Exception as e:  # 單一服務失敗不影響其他
            errors.append(f"Cloudflare {name}: {e}")
            log(f"  ❌ {name}: {e}")

    def d1():
        dbs = cf.pages(f"{A}/d1/database", per_page=100)
        (d / "d1").mkdir()
        write_json(d / "d1/_list.json", dbs)
        summary["D1 資料庫"] = len(dbs)
        wrangler = which("wrangler")
        if dbs and not wrangler:
            raise RuntimeError("找不到 wrangler（npm install -g wrangler）")
        env = tool_env()
        env.update(CLOUDFLARE_API_TOKEN=token, CLOUDFLARE_ACCOUNT_ID=acct)
        for db in dbs:
            log(f"  D1: {db['name']}")
            if _run([wrangler, "d1", "export", db["name"], "--remote", "--output",
                     str(d / "d1" / f"{db['name']}.sql")], log, env=env, stdin=subprocess.DEVNULL) != 0:
                errors.append(f"D1 {db['name']} 匯出失敗")

    def kv():
        nss = cf.pages(f"{A}/storage/kv/namespaces", per_page=100)
        (d / "kv").mkdir()
        write_json(d / "kv/_namespaces.json", nss)
        total = 0
        for ns in nss:
            log(f"  KV: {ns['title']}")
            nd = d / "kv" / ns["id"]
            (nd / "values").mkdir(parents=True)
            keys, cursor = [], None
            while True:
                params = {"limit": 1000, **({"cursor": cursor} if cursor else {})}
                j = cf.get(f"{A}/storage/kv/namespaces/{ns['id']}/keys", **params)
                keys += j["result"]
                cursor = (j.get("result_info") or {}).get("cursor")
                if not cursor:
                    break
            write_json(nd / "keys.json", keys)
            for k in keys:
                enc = quote(k["name"], safe="")
                try:
                    (nd / "values" / enc[:200]).write_bytes(
                        cf.get(f"{A}/storage/kv/namespaces/{ns['id']}/values/{enc}", raw=True))
                except Exception:
                    errors.append(f"KV {ns['title']}/{k['name']}")
            total += len(keys)
        summary["KV namespace"] = f"{len(nss)}（共 {total} 筆）"

    def dns():
        zones = cf.pages("/zones", per_page=50, **{"account.id": acct})
        (d / "dns").mkdir()
        write_json(d / "dns/_zones.json", [{"id": z["id"], "name": z["name"]} for z in zones])
        summary["網域 (DNS)"] = len(zones)
        for z in zones:
            log(f"  DNS: {z['name']}")
            (d / "dns" / f"{z['name']}.txt").write_bytes(cf.get(f"/zones/{z['id']}/dns_records/export", raw=True))
            try:
                write_json(d / "dns" / f"{z['name']}.settings.json", cf.get(f"/zones/{z['id']}/settings")["result"])
            except Exception:
                pass

    def workers():
        ws = cf.get(f"{A}/workers/scripts")["result"] or []
        (d / "workers").mkdir()
        write_json(d / "workers/_list.json", ws)
        summary["Workers"] = len(ws)
        for w in ws:
            log(f"  Worker: {w['id']}")
            wd = d / "workers" / w["id"]
            wd.mkdir()
            (wd / "script.raw").write_bytes(cf.get(f"{A}/workers/scripts/{w['id']}", raw=True))
            try:
                write_json(wd / "settings.json", cf.get(f"{A}/workers/scripts/{w['id']}/settings")["result"])
            except Exception:
                pass

    def pages():
        ps = cf.get(f"{A}/pages/projects")["result"] or []
        (d / "pages").mkdir()
        write_json(d / "pages/_list.json", ps)
        summary["Pages 專案"] = len(ps)

    def r2():
        env = r2_env(acct)
        if env is None:
            summary["R2 bucket"] = "未備份（未設定 R2 key）"
            return
        rclone = which("rclone")
        if not rclone:
            raise RuntimeError("找不到 rclone")
        j = cf.get(f"{A}/r2/buckets")
        write_json(d / "_r2_buckets.json", j)
        buckets = (j["result"] or {}).get("buckets", [])
        summary["R2 bucket"] = len(buckets)
        for b in buckets:
            log(f"  R2: {b['name']}")
            if _run([rclone, "sync", f"r2:{b['name']}", str(staging / "cloudflare-r2" / b["name"])],
                    log, env=env, stdin=subprocess.DEVNULL) != 0:
                errors.append(f"R2 {b['name']} 同步失敗")

    for name, fn in [("d1", d1), ("kv", kv), ("dns", dns), ("workers", workers), ("pages", pages), ("r2", r2)]:
        if svc.get(name, True):
            step(name, fn)
    write_json(d / "SUMMARY.json", summary)
    return summary, errors


RUNNERS = {"claude": backup_claude, "github": backup_github, "cloudflare": backup_cloudflare}
LABELS = {"claude": "Claude", "github": "GitHub", "cloudflare": "Cloudflare"}
