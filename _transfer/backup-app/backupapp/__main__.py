"""指令：
  run [--source claude|github|cloudflare ...] [--scheduled]   執行備份
  ui                                                           開啟管理介面（不含系統匣）
  tray                                                         系統匣圖示 + 管理介面
  estimate                                                     估算需要的硬碟容量
  setup                                                        建立設定、安裝排程與開機自動啟動
"""
import argparse
import json
import sys
import webbrowser

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(argv=None):
    p = argparse.ArgumentParser(prog="backupapp")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--source", action="append", choices=["claude", "github", "cloudflare"])
    r.add_argument("--scheduled", action="store_true")
    sub.add_parser("ui")
    sub.add_parser("tray")
    sub.add_parser("estimate")
    st = sub.add_parser("setup")
    st.add_argument("--import-from", help="可攜硬碟上的 BackupApp 資料夾，帶入其設定")
    m = sub.add_parser("migrate")
    m.add_argument("task", choices=["claude", "secrets", "github", "cloudflare"])
    m.add_argument("--from", dest="src", required=True, help="還原出來的備份資料夾")
    m.add_argument("--apply", action="store_true", help="真的執行（預設只預覽）")
    m.add_argument("--owner", default="", help="目標 GitHub 帳號或 organization")
    m.add_argument("--account", default="", help="目標 Cloudflare Account ID")
    m.add_argument("--no-remap", action="store_true")
    m.add_argument("--log")
    sub.add_parser("install-rules")
    a = p.parse_args(argv)

    if a.cmd == "run":
        from . import engine
        return engine.run(a.source, "scheduled" if a.scheduled else "manual")
    if a.cmd == "ui":
        from . import web
        print("管理介面：", web.url())
        webbrowser.open(web.url())
        web.serve()
    if a.cmd == "tray":
        from . import tray
        tray.main()
    if a.cmd == "estimate":
        from .estimate import estimate
        print(json.dumps(estimate(), ensure_ascii=False, indent=2))
    if a.cmd == "migrate":
        from . import migrate
        return migrate.run(a.task, a.src, a.apply, a.owner, a.account, not a.no_remap, a.log)
    if a.cmd == "install-rules":
        from . import rules
        print("已寫入", rules.install())
    if a.cmd == "setup":
        from pathlib import Path
        from . import rules, scheduler
        from .config import load_config, read_json, save_config
        cfg = load_config()
        if a.import_from:
            kit = Path(a.import_from).resolve()
            old = read_json(kit / "config.json")
            if old:
                old["backup_disk"] = str(kit.parent)          # 這台電腦上硬碟的實際路徑
                old["staging"] = cfg["staging"]               # 暫存區用這台電腦的預設
                old["extra_destinations"] = []                # 第二份位置是舊電腦的路徑，請重新設定
                cfg = save_config(old)
                print("已帶入硬碟上的設定，備份硬碟：", cfg["backup_disk"])
        print("Claude Code 可攜原則：", rules.install())
        print("排程：", scheduler.apply(cfg))
        scheduler.install_autostart()
        print("已設定登入時自動啟動系統匣圖示")
    return 0


if __name__ == "__main__":
    sys.exit(main())
