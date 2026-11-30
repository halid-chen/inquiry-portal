"""系統匣 / 選單列圖示：開啟管理介面、立即備份、結束。"""
import webbrowser

from . import web


def _icon_image():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((6, 10, 58, 54), 10, fill=(37, 99, 235, 255))
    d.rectangle((16, 22, 48, 28), fill=(255, 255, 255, 255))
    d.rectangle((16, 34, 48, 40), fill=(255, 255, 255, 200))
    return img


def main():
    try:
        web.serve(block=False)
    except OSError:
        pass  # 已有另一個實例在跑，仍可開圖示
    try:
        import pystray
    except Exception:
        webbrowser.open(web.url())
        import time
        while True:
            time.sleep(3600)

    def open_ui(icon=None, item=None):
        webbrowser.open(web.url())

    def run_now(icon, item):
        web.spawn_run()
        icon.notify("已開始備份", "備份管理")

    icon = pystray.Icon("backupapp", _icon_image(), "備份管理", menu=pystray.Menu(
        pystray.MenuItem("開啟備份管理", open_ui, default=True),
        pystray.MenuItem("立即備份", run_now),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("結束", lambda i, _: i.stop()),
    ))
    icon.run()
