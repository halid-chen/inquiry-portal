"""設定檔、路徑與共用工具。"""
import copy
import json
import os
import platform
import shutil
from pathlib import Path

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

HOME = Path.home()
DATA_DIR = Path(os.environ.get("BACKUPAPP_HOME", HOME / ".backupapp"))
APP_DIR = Path(__file__).resolve().parent.parent          # 含 launch.py 的資料夾
CONFIG_FILE = DATA_DIR / "config.json"
STATUS_FILE = DATA_DIR / "status.json"
LOG_DIR = DATA_DIR / "logs"
LOCK_FILE = DATA_DIR / "run.lock"
TOKEN_FILE = DATA_DIR / "ui-token"
PORT = 8765

SOURCES = ["claude", "github", "cloudflare"]
CF_SERVICES = ["d1", "kv", "dns", "workers", "pages", "r2"]

DEFAULT_CONFIG = {
    "backup_disk": "E:\\" if IS_WIN else "/Volumes/BackupDisk",
    "staging": str(HOME / "backup-staging"),
    "schedule": {"enabled": True, "frequency": "weekly", "weekday": 0, "day": 1, "hour": 3, "minute": 0},
    "retention": {"weekly": 8, "monthly": 12},
    "claude_export_reminder_days": 30,
    "extra_destinations": [],          # 第二份備份位置（另一顆硬碟、Google Drive 同步資料夾…）
    "include_secrets": False,          # 把備份用的 token 也加密放進備份（方便新電腦一次還原）
    "sources": {
        "claude": {"enabled": True},
        "github": {"enabled": True, "user": "", "orgs": [], "token_type": "fine"},
        "cloudflare": {"enabled": True, "account_id": "", "services": {s: True for s in CF_SERVICES}},
    },
}


def _merge(base, override):
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def ensure_dirs():
    for d in (DATA_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_config():
    ensure_dirs()
    if CONFIG_FILE.exists():
        return _merge(DEFAULT_CONFIG, json.loads(CONFIG_FILE.read_text("utf-8")))
    save_config(DEFAULT_CONFIG)
    return copy.deepcopy(DEFAULT_CONFIG)


def save_config(cfg):
    ensure_dirs()
    cfg = _merge(DEFAULT_CONFIG, cfg)
    write_json(CONFIG_FILE, cfg)
    return cfg


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except Exception:
        return default


def write_json(path, data):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)


def tool_env():
    """排程執行時 PATH 很精簡，補上常見的工具安裝位置。"""
    env = os.environ.copy()
    extra = []
    if IS_MAC:
        extra = ["/opt/homebrew/bin", "/usr/local/bin", str(HOME / ".local/bin")]
    elif IS_WIN:
        la, ad = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
        extra = [rf"{la}\Microsoft\WinGet\Links", rf"{ad}\npm", r"C:\Program Files\nodejs", r"C:\Program Files\Git\cmd"]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    return env


def which(name):
    return shutil.which(name, path=tool_env()["PATH"])


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def human(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
