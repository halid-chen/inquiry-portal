"""備份流程：鎖定 → 各來源 → restic 寫入硬碟 → 更新狀態 → 通知。"""
import json
import os
import platform
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from . import secrets
from .config import (APP_DIR, IS_MAC, IS_WIN, LOCK_FILE, LOG_DIR, SOURCES, STATUS_FILE,
                     load_config, read_json, tool_env, which, write_json)
from .portable import export_kit
from .sources import LABELS, RUNNERS


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------- 狀態
def get_status():
    st = read_json(STATUS_FILE, {}) or {}
    st.setdefault("sources", {})
    st["running"] = _lock_alive()
    return st


def _update_status(**kw):
    st = read_json(STATUS_FILE, {}) or {}
    st.setdefault("sources", {})
    for k, v in kw.items():
        if k == "source":
            name, data = v
            st["sources"].setdefault(name, {}).update(data)
        else:
            st[k] = v
    write_json(STATUS_FILE, st)


# ---------------------------------------------------------------- 執行鎖
def _pid_alive(pid):
    if IS_WIN:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _lock_alive():
    try:
        return _pid_alive(int(LOCK_FILE.read_text().strip()))
    except Exception:
        return False


def _acquire():
    if _lock_alive():
        return False
    LOCK_FILE.write_text(str(os.getpid()))
    return True


# ---------------------------------------------------------------- 通知
def notify(title, msg):
    try:
        if IS_MAC:
            subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "{title}"'], timeout=10)
        elif IS_WIN:
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$n=New-Object System.Windows.Forms.NotifyIcon;$n.Icon=[System.Drawing.SystemIcons]::Information;"
                f"$n.Visible=$true;$n.ShowBalloonTip(10000,'{title}','{msg}','Info');Start-Sleep 11;$n.Dispose()"
            )
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                             creationflags=0x08000000)
    except Exception:
        pass


# ---------------------------------------------------------------- restic
def restic(args, cfg, log=None, check=False, repo=None):
    exe = which("restic")
    if not exe:
        raise RuntimeError("找不到 restic，請重新執行安裝程式")
    env = tool_env()
    env["RESTIC_PASSWORD"] = env["RESTIC_FROM_PASSWORD"] = secrets.get("restic_password")
    if not env["RESTIC_PASSWORD"]:
        raise RuntimeError("尚未設定 restic 密碼")
    repo = str(repo or Path(cfg["backup_disk"]) / "restic-repo")
    p = subprocess.run([exe, "-r", repo] + args, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if log:
        for line in (p.stdout + p.stderr).splitlines()[-20:]:
            log("    " + line)
    if check and p.returncode != 0:
        raise RuntimeError(f"restic {args[0]} 失敗：{p.stderr.strip()[-300:]}")
    return p


def disk_ok(cfg):
    return Path(cfg["backup_disk"]).exists()


def disk_usage(cfg):
    try:
        u = shutil.disk_usage(cfg["backup_disk"])
        return {"total": u.total, "free": u.free, "used": u.used}
    except Exception:
        return None


def snapshots(cfg):
    p = restic(["snapshots", "--json"], cfg)
    return json.loads(p.stdout or "[]") if p.returncode == 0 else []


def restore(cfg, snapshot_id, target):
    Path(target).mkdir(parents=True, exist_ok=True)
    p = restic(["restore", snapshot_id, "--target", target], cfg)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-500:])
    return target


def _maintain(cfg, repo, log, errors, label):
    r = cfg["retention"]
    if restic(["forget", "--keep-weekly", str(r["weekly"]), "--keep-monthly", str(r["monthly"]), "--prune"],
              cfg, log, repo=repo).returncode != 0:
        errors.append(f"{label}：清理舊版本失敗")
    if restic(["check"], cfg, log, repo=repo).returncode != 0:
        errors.append(f"{label}：完整性檢查失敗")


# ---------------------------------------------------------------- 主流程
def run(only=None, trigger="manual"):
    cfg = load_config()
    if not _acquire():
        print("已有備份正在執行")
        return 3
    started = time.time()
    log_path = LOG_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.log"
    lf = open(log_path, "w", encoding="utf-8")

    def log(msg):
        line = f"[{datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        lf.write(line + "\n")
        lf.flush()

    errors = []
    try:
        targets = [s for s in (only or SOURCES) if cfg["sources"][s]["enabled"] or only]
        _update_status(current="準備中", last_run={"started": now(), "trigger": trigger, "log": log_path.name,
                                                  "sources": targets, "result": "running"})
        log(f"===== 開始備份（{trigger}）：{', '.join(targets)} =====")
        if not disk_ok(cfg):
            raise RuntimeError(f"找不到備份硬碟 {cfg['backup_disk']}，請接上後再執行")
        staging = Path(cfg["staging"])
        staging.mkdir(parents=True, exist_ok=True)

        for s in targets:
            _update_status(current=LABELS[s])
            log(f"--- {LABELS[s]} ---")
            t0 = time.time()
            try:
                summary, errs = RUNNERS[s](cfg, staging, log)
                state = "warning" if errs else "ok"
                errors += errs
                msg = "；".join(errs[:5])
            except Exception as e:
                summary, state, msg = {}, "error", str(e)
                errors.append(f"{LABELS[s]}: {e}")
                log(f"❌ {e}")
            data = {"last_run": now(), "last_status": state, "message": msg, "seconds": int(time.time() - t0)}
            if summary:
                data["summary"] = summary
            if state != "error":
                data["last_success"] = now()
            _update_status(source=(s, data))

        # 重建手冊與工具本身一起放進備份
        _update_status(current="寫入硬碟")
        kit = staging / "_kit"
        if kit.exists():
            shutil.rmtree(kit)
        shutil.copytree(APP_DIR, kit, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", "venv"))
        write_json(staging / "manifest.json", {"date": now(), "host": platform.node(), "os": platform.system(),
                                               "home": str(Path.home()), "errors": errors})
        vault = staging / "_secrets.json"
        if cfg.get("include_secrets"):
            write_json(vault, {n: secrets.get(n) for n in secrets.BACKUP_SECRETS if n != "restic_password"})

        log("--- restic ---")
        repo = Path(cfg["backup_disk"]) / "restic-repo"
        if not (repo / "config").exists():
            log("  首次使用，初始化加密備份庫")
            restic(["init"], cfg, log, check=True)
        try:
            restic(["backup", str(staging), "--tag", trigger, "--host", platform.node()], cfg, log, check=True)
        finally:
            vault.unlink(missing_ok=True)          # 明文 token 不留在本機
        _maintain(cfg, repo, log, errors, "主硬碟")

        # 可攜套件：讓任何電腦插上硬碟就能還原
        _update_status(current="更新可攜套件")
        log("--- 可攜套件 ---")
        try:
            export_kit(cfg, log)
        except Exception as e:
            errors.append(f"可攜套件更新失敗：{e}")

        # 第二份備份（異地 / 另一顆硬碟）
        for dest in cfg.get("extra_destinations") or []:
            _update_status(current=f"複製到 {dest}")
            log(f"--- 第二份：{dest} ---")
            try:
                d2 = Path(dest) / "restic-repo"
                if not Path(dest).exists():
                    raise RuntimeError("位置不存在")
                if not (d2 / "config").exists():
                    restic(["init", "--from-repo", str(repo), "--copy-chunker-params"], cfg, log, check=True,
                           repo=d2)
                restic(["copy", "--from-repo", str(repo)], cfg, log, check=True, repo=d2)
                _maintain(cfg, d2, log, errors, dest)
                shutil.copy2(APP_DIR / "RESTORE.md", Path(dest) / "START-HERE.md")
            except Exception as e:
                errors.append(f"第二份 {dest}：{e}")
        result = "warning" if errors else "ok"
    except Exception as e:
        log(f"❌ {e}")
        errors.append(str(e))
        result = "error"
    finally:
        dur = int(time.time() - started)
        st = read_json(STATUS_FILE, {}) or {}
        last = st.get("last_run", {})
        last.update(finished=now(), result=result, errors=errors, seconds=dur)
        _update_status(current=None, last_run=last, **({"last_success": now()} if result != "error" else {}))
        log(f"===== 結束：{result}，耗時 {dur // 60} 分 {dur % 60} 秒 =====")
        lf.close()
        try:
            LOCK_FILE.unlink()
        except Exception:
            pass
    if result == "ok":
        notify("備份完成", "全部成功")
    else:
        notify("備份有問題", f"{len(errors)} 個問題，請打開備份管理查看")
    return 0 if result == "ok" else 2
