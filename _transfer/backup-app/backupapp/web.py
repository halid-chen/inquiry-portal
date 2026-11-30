"""本機管理介面：只監聽 127.0.0.1，所有 API 需要啟動時產生的一次性 token。"""
import json
import re
import secrets as pysecrets
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import engine, scheduler, secrets
from .config import (APP_DIR, CF_SERVICES, IS_WIN, LOG_DIR, PORT, SOURCES, TOKEN_FILE, ensure_dirs,
                     load_config, save_config)

STATIC = Path(__file__).parent / "static"
_estimate = {"running": False, "result": None, "error": None}


def get_token():
    ensure_dirs()
    if not TOKEN_FILE.exists():
        TOKEN_FILE.write_text(pysecrets.token_urlsafe(24))
    return TOKEN_FILE.read_text().strip()


def url():
    return f"http://127.0.0.1:{PORT}/#t={get_token()}"


def spawn_run(sources=None):
    args = [sys.executable, str(APP_DIR / "launch.py"), "run"]
    for s in sources or []:
        args += ["--source", s]
    kw = {"creationflags": 0x08000000} if IS_WIN else {"start_new_session": True}
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)


def _validate(cfg):
    s = cfg["schedule"]
    assert s["frequency"] in ("daily", "weekly", "monthly")
    assert 0 <= int(s["weekday"]) <= 6 and 1 <= int(s["day"]) <= 28
    assert 0 <= int(s["hour"]) <= 23 and 0 <= int(s["minute"]) <= 59
    assert int(cfg["retention"]["weekly"]) >= 1 and int(cfg["retention"]["monthly"]) >= 0
    for k in SOURCES:
        cfg["sources"][k]["enabled"] = bool(cfg["sources"][k]["enabled"])
    gh = cfg["sources"]["github"]
    cfg["include_secrets"] = bool(cfg.get("include_secrets"))
    cfg["extra_destinations"] = [d.strip() for d in cfg.get("extra_destinations", []) if d.strip()]
    gh["orgs"] = [o.strip() for o in gh.get("orgs", []) if re.fullmatch(r"[A-Za-z0-9-]+", o.strip() or "-")]
    assert gh.get("token_type") in ("fine", "classic")
    cfg["sources"]["cloudflare"]["services"] = {k: bool(cfg["sources"]["cloudflare"]["services"].get(k, True))
                                                for k in CF_SERVICES}
    return cfg


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    # ---- 安全檢查：只接受本機 Host + 正確 token
    def _guard(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            self._send(403, {"error": "forbidden"})
            return False
        if self.path.startswith("/api/") and self.headers.get("X-Token") != get_token():
            self._send(401, {"error": "token 錯誤，請從系統匣圖示重新開啟"})
            return False
        return True

    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        if not self._guard():
            return
        u = urlparse(self.path)
        p = u.path
        try:
            if p == "/":
                return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if p == "/api/state":
                cfg = load_config()
                return self._send(200, {
                    "config": cfg, "secrets": secrets.presence(), "secret_labels": secrets.NAMES,
                    "status": engine.get_status(), "schedule_text": scheduler.describe(cfg),
                    "disk": {"present": engine.disk_ok(cfg), "usage": engine.disk_usage(cfg)},
                    "estimate": _estimate,
                    "rules_installed": __import__("backupapp.rules", fromlist=["x"]).installed(),
                    "exports": sorted(
                        [{"name": f.name, "mtime": f.stat().st_mtime} for f in
                         (Path(cfg["staging"]) / "claude/exports").glob("*")] if
                        (Path(cfg["staging"]) / "claude/exports").exists() else [],
                        key=lambda x: -x["mtime"]),
                })
            if p == "/api/logs":
                files = sorted(LOG_DIR.glob("2*.log"), reverse=True)[:50]
                return self._send(200, [f.name for f in files])
            if p == "/api/log":
                name = parse_qs(u.query).get("name", [""])[0]
                f = LOG_DIR / Path(name).name
                return self._send(200, {"text": f.read_text("utf-8", "replace") if f.exists() else ""})
            if p == "/api/snapshots":
                return self._send(200, engine.snapshots(load_config()))
            self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})

    def do_POST(self):
        if not self._guard():
            return
        p = urlparse(self.path).path
        try:
            if p == "/api/upload-export":                      # claude.ai 匯出檔
                name = Path(unquote(self.headers.get("X-Filename", "export.zip"))).name
                cfg = load_config()
                d = Path(cfg["staging"]) / "claude/exports"
                d.mkdir(parents=True, exist_ok=True)
                (d / name).write_bytes(self._body())
                return self._send(200, {"ok": True, "name": name})
            data = json.loads(self._body() or b"{}")
            if p == "/api/config":
                cfg = save_config(_validate(data))
                return self._send(200, {"ok": True, "schedule_text": scheduler.apply(cfg)})
            if p == "/api/secret":
                secrets.set(data["name"], data.get("value", ""))
                return self._send(200, {"ok": True})
            if p == "/api/run":
                if engine.get_status()["running"]:
                    return self._send(409, {"error": "已有備份正在執行"})
                spawn_run([s for s in data.get("sources", []) if s in SOURCES])
                return self._send(200, {"ok": True})
            if p == "/api/estimate":
                if not _estimate["running"]:
                    threading.Thread(target=_run_estimate, daemon=True).start()
                return self._send(200, {"ok": True})
            if p == "/api/migrate":
                if data.get("task") not in ("claude", "secrets", "github", "cloudflare"):
                    return self._send(400, {"error": "unknown task"})
                from datetime import datetime
                name = f"{datetime.now():%Y%m%d-%H%M%S}-migrate-{data['task']}.log"
                args = [sys.executable, str(APP_DIR / "launch.py"), "migrate", data["task"], "--from",
                        data.get("from", ""), "--owner", data.get("owner", ""), "--account",
                        data.get("account", ""), "--log", name]
                if data.get("apply"):
                    args.append("--apply")
                if not data.get("remap", True):
                    args.append("--no-remap")
                kw = {"creationflags": 0x08000000} if IS_WIN else {"start_new_session": True}
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
                return self._send(200, {"ok": True, "log": name})
            if p == "/api/rules":
                from . import rules
                return self._send(200, {"ok": True, "path": rules.install() if data.get("install", True) else rules.uninstall()})
            if p == "/api/restore":
                if not re.fullmatch(r"[0-9a-f]{8,64}|latest", data.get("snapshot", "")):
                    return self._send(400, {"error": "版本 ID 不正確"})
                target = engine.restore(load_config(), data["snapshot"], data["target"])
                return self._send(200, {"ok": True, "target": target})
            self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, {"error": str(e)})


def _run_estimate():
    from .estimate import estimate
    _estimate.update(running=True, error=None)
    try:
        _estimate["result"] = estimate()
    except Exception as e:
        _estimate["error"] = str(e)
    finally:
        _estimate["running"] = False


def serve(block=True):
    get_token()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    if block:
        srv.serve_forever()
    else:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
