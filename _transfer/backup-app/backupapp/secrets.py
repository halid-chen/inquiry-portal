"""密鑰：存在系統的安全儲存（Mac Keychain / Windows 認證管理員），不寫進任何檔案。"""
import os

SERVICE = "backupapp"
NAMES = {
    "restic_password": "restic 加密密碼",
    "github_token": "GitHub token（唯讀）",
    "cloudflare_token": "Cloudflare API token（唯讀）",
    "r2_access_key": "R2 Access Key ID",
    "r2_secret_key": "R2 Secret Access Key",
    "restore_github_token": "【還原用】目標 GitHub token（需寫入權限）",
    "restore_cloudflare_token": "【還原用】目標 Cloudflare token（需編輯權限）",
    "restore_r2_access_key": "【還原用】目標 R2 Access Key ID",
    "restore_r2_secret_key": "【還原用】目標 R2 Secret Access Key",
}
BACKUP_SECRETS = ["restic_password", "github_token", "cloudflare_token", "r2_access_key", "r2_secret_key"]

try:
    import keyring
except Exception:  # pragma: no cover
    keyring = None


def get(name):
    env = os.environ.get("BACKUPAPP_" + name.upper())
    if env:
        return env
    if keyring is None:
        return ""
    try:
        return keyring.get_password(SERVICE, name) or ""
    except Exception:
        return ""


def set(name, value):
    if name not in NAMES:
        raise ValueError("unknown secret")
    if keyring is None:
        raise RuntimeError("系統密鑰儲存不可用")
    if value:
        keyring.set_password(SERVICE, name, value)
    else:
        try:
            keyring.delete_password(SERVICE, name)
        except Exception:
            pass


def presence():
    return {n: bool(get(n)) for n in NAMES}
