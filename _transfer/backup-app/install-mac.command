#!/bin/bash
# Mac 安裝：在 Finder 雙擊此檔，或在終端機執行  bash install-mac.command
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
IMPORT=""
[ "${1:-}" = "--import-from" ] && IMPORT="--import-from=$2"
HOME_DIR="$HOME/.backupapp"
APP="$HOME_DIR/app"

echo "== 1/4 安裝必要工具（Homebrew）=="
if ! command -v brew >/dev/null; then
  echo "請先安裝 Homebrew：https://brew.sh （複製網頁上的指令到終端機執行），裝好後再執行本程式"; exit 1
fi
brew install python@3.12 restic rclone node git git-lfs
npm install -g wrangler

echo "== 2/4 安裝 App =="
mkdir -p "$HOME_DIR"
rm -rf "$APP"; mkdir -p "$APP"
cp -R "$SRC/backupapp" "$SRC/launch.py" "$SRC/RESTORE.md" "$SRC/requirements.txt" "$SRC/install-mac.command" "$SRC/install-windows.ps1" "$SRC/README.md" "$APP/"
PY="$(brew --prefix python@3.12)/bin/python3.12"
[ -x "$HOME_DIR/venv/bin/python" ] || "$PY" -m venv "$HOME_DIR/venv"
"$HOME_DIR/venv/bin/pip" install -q --upgrade pip
"$HOME_DIR/venv/bin/pip" install -q -r "$APP/requirements.txt"

echo "== 3/4 建立排程與開機自動啟動 =="
"$HOME_DIR/venv/bin/python" "$APP/launch.py" setup ${IMPORT:+"$IMPORT"}

echo "== 4/4 開啟管理介面 =="
sleep 2
open "http://127.0.0.1:8765/#t=$(cat "$HOME_DIR/ui-token")"
echo
echo "完成！選單列右上角會出現備份圖示。"
echo "第一次使用：在管理介面的「設定」填帳號、「密鑰」填 token，然後按「立即備份全部」。"
echo "若 macOS 詢問是否允許存取外接磁碟，請按「允許」。"
