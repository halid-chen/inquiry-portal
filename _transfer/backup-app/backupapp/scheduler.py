"""把排程寫進作業系統：Mac 用 launchd，Windows 用工作排程器。另外設定開機自動啟動系統匣圖示。"""
import os
import subprocess
import sys
from pathlib import Path

from .config import APP_DIR, HOME, IS_MAC, IS_WIN, LOG_DIR, load_config

LABEL = "com.backupapp.scheduled"
TRAY_LABEL = "com.backupapp.tray"
WIN_TASK = "BackupApp Scheduled"
WEEKDAYS_WIN = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]


def _python(gui=False):
    exe = Path(sys.executable)
    if IS_WIN and gui:
        w = exe.with_name("pythonw.exe")
        if w.exists():
            return str(w)
    return str(exe)


LAUNCH = str(APP_DIR / "launch.py")


def _plist(label, args, calendar=None, run_at_load=False):
    cal = ""
    if calendar:
        cal = "<key>StartCalendarInterval</key><dict>" + "".join(
            f"<key>{k}</key><integer>{v}</integer>" for k, v in calendar.items()) + "</dict>"
    prog = "".join(f"<string>{a}</string>" for a in args)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{label}</string>
<key>ProgramArguments</key><array>{prog}</array>
{cal}
{"<key>RunAtLoad</key><true/>" if run_at_load else ""}
<key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
<key>StandardOutPath</key><string>{LOG_DIR / (label + ".out")}</string>
<key>StandardErrorPath</key><string>{LOG_DIR / (label + ".out")}</string>
</dict></plist>"""


def _launchctl_load(label, content):
    path = HOME / "Library/LaunchAgents" / f"{label}.plist"
    path.parent.mkdir(parents=True, exist_ok=True)
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(path)], capture_output=True)
    if content is None:
        path.unlink(missing_ok=True)
        return
    path.write_text(content, "utf-8")
    subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(path)], check=True, capture_output=True)


def apply(cfg=None):
    """依設定安裝或移除排程。回傳一段描述文字。"""
    cfg = cfg or load_config()
    s = cfg["schedule"]
    if IS_MAC:
        if not s["enabled"]:
            _launchctl_load(LABEL, None)
            return "已停用排程"
        cal = {"Hour": s["hour"], "Minute": s["minute"]}
        if s["frequency"] == "weekly":
            cal["Weekday"] = s["weekday"]
        elif s["frequency"] == "monthly":
            cal["Day"] = s["day"]
        _launchctl_load(LABEL, _plist(LABEL, [_python(), LAUNCH, "run", "--scheduled"], cal))
    elif IS_WIN:
        if not s["enabled"]:
            subprocess.run(["schtasks", "/Delete", "/TN", WIN_TASK, "/F"], capture_output=True)
            return "已停用排程"
        at = f"{s['hour']:02d}:{s['minute']:02d}"
        trig = {
            "daily": f"New-ScheduledTaskTrigger -Daily -At {at}",
            "weekly": f"New-ScheduledTaskTrigger -Weekly -DaysOfWeek {['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][s['weekday']]} -At {at}",
            # 每月：用 schtasks 語法較簡單
            "monthly": None,
        }[s["frequency"]]
        if trig is None:
            subprocess.run(["schtasks", "/Create", "/F", "/TN", WIN_TASK, "/SC", "MONTHLY", "/D", str(s["day"]),
                            "/ST", at, "/TR", f'"{_python(True)}" "{LAUNCH}" run --scheduled'],
                           check=True, capture_output=True)
        else:
            ps = (
                f"$a=New-ScheduledTaskAction -Execute '{_python(True)}' -Argument '\"{LAUNCH}\" run --scheduled';"
                f"$t={trig};"
                "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 24);"
                f"Register-ScheduledTask -TaskName '{WIN_TASK}' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
    return describe(cfg)


def describe(cfg=None):
    s = (cfg or load_config())["schedule"]
    if not s["enabled"]:
        return "排程已停用"
    t = f"{s['hour']:02d}:{s['minute']:02d}"
    wd = "日一二三四五六"[s["weekday"]]
    return {"daily": f"每天 {t}", "weekly": f"每週{wd} {t}", "monthly": f"每月 {s['day']} 號 {t}"}[s["frequency"]]


def install_autostart():
    """登入時自動啟動系統匣圖示。"""
    if IS_MAC:
        _launchctl_load(TRAY_LABEL, _plist(TRAY_LABEL, [_python(), LAUNCH, "tray"], run_at_load=True))
    elif IS_WIN:
        startup = Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs\Startup"
        (startup / "BackupApp.cmd").write_text(f'@start "" "{_python(True)}" "{LAUNCH}" tray\r\n', "utf-8")
