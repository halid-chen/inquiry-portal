"""可攜套件：每次備份後，把 App、設定（不含密鑰）、各平台 restic 執行檔、啟動腳本寫到備份硬碟，
讓任何一台 Mac / Windows 電腦插上硬碟就能還原，不依賴原本的電腦。"""
import bz2
import io
import shutil
import zipfile
from pathlib import Path

import requests

from .config import APP_DIR, write_json

RESTIC_VERSION = "0.17.3"
RESTIC_BUILDS = {
    "restic-mac-arm64": f"restic_{RESTIC_VERSION}_darwin_arm64.bz2",
    "restic-mac-intel": f"restic_{RESTIC_VERSION}_darwin_amd64.bz2",
    "restic-windows.exe": f"restic_{RESTIC_VERSION}_windows_amd64.zip",
    "restic-linux": f"restic_{RESTIC_VERSION}_linux_amd64.bz2",
}

START_MAC = """#!/bin/bash
# 在任何一台 Mac 上雙擊：安裝備份管理 App，並自動帶入這顆硬碟的設定
cd "$(dirname "$0")"
bash app/install-mac.command --import-from "$(pwd)"
"""

START_WIN = """@echo off
rem 在任何一台 Windows 上雙擊：安裝備份管理 App，並自動帶入這顆硬碟的設定
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\\install-windows.ps1" -ImportFrom "%~dp0."
pause
"""


def _download_restic(tools, log):
    tools.mkdir(parents=True, exist_ok=True)
    for name, asset in RESTIC_BUILDS.items():
        dst = tools / name
        if dst.exists() and (tools / f".v{RESTIC_VERSION}").exists():
            continue
        url = f"https://github.com/restic/restic/releases/download/v{RESTIC_VERSION}/{asset}"
        log(f"  下載 {name}")
        data = requests.get(url, timeout=300).content
        if asset.endswith(".bz2"):
            data = bz2.decompress(data)
        else:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                data = z.read(next(n for n in z.namelist() if n.endswith(".exe")))
        dst.write_bytes(data)
        try:
            dst.chmod(0o755)
        except OSError:
            pass
    (tools / f".v{RESTIC_VERSION}").touch()


def export_kit(cfg, log):
    """寫到 <硬碟>/BackupApp/。單一步驟失敗不影響備份本身。"""
    disk = Path(cfg["backup_disk"])
    root = disk / "BackupApp"
    app = root / "app"
    if app.exists():
        shutil.rmtree(app)
    shutil.copytree(APP_DIR, app, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "venv", ".venv"))
    # 設定檔（不含任何密鑰；硬碟路徑與暫存區在新電腦上會重新判斷）
    write_json(root / "config.json", cfg)
    (root / "Start-Mac.command").write_text(START_MAC, "utf-8", newline="\n")
    try:
        (root / "Start-Mac.command").chmod(0o755)
    except OSError:
        pass
    (root / "Start-Windows.cmd").write_text(START_WIN, "utf-8", newline="\r\n")
    shutil.copy2(APP_DIR / "RESTORE.md", disk / "START-HERE.md")
    try:
        _download_restic(root / "tools", log)
    except Exception as e:
        log(f"  ⚠️ 下載 restic 執行檔失敗（下次再試）：{e}")
