"""Windows 的系统功能。和 clawd_mac.py 提供同样的名字，只用标准库。"""
import ctypes
import os
import sys
import winreg
from ctypes import wintypes

import clawd_agents as agents

KEY = "#010203"      # 透明色
FONT, FONT_SIZE, MONO = "Microsoft YaHei UI", 10, "Consolas"
MENU_CLICKS = ("<Button-3>",)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (AttributeError, OSError):
    pass


class LastInput(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def away_seconds():
    """键盘鼠标已经多久没动。"""
    info = LastInput(ctypes.sizeof(LastInput), 0)
    user32.GetLastInputInfo(ctypes.byref(info))
    return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def work_area():
    """主屏去掉任务栏后的区域。"""
    r = wintypes.RECT()
    user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def fullscreen():
    """正在全屏打游戏、看视频或放幻灯片。"""
    state = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    return state.value in (2, 3, 4)


RUN_KEY, RUN_NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", "ClawdJetpack"


def autostart(on=None):
    """不传参数是查询，传 True / False 是打开或关闭开机自启。"""
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        if on:
            me = f'"{sys.executable}"'
            if not agents.FROZEN:
                me = f'"{agents.python(True)}" "{os.path.join(agents.HERE, "clawd.pyw")}"'
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, me)
        try:
            if on is False:
                winreg.DeleteValue(k, RUN_NAME)
            return bool(winreg.QueryValueEx(k, RUN_NAME)[0])
        except FileNotFoundError:
            return False


# ---------- 找能站的窗口 ----------
dwm = ctypes.WinDLL("dwmapi")
win = ctypes.WinDLL("user32")
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
win.EnumWindows.argtypes = [ENUM, wintypes.LPARAM]
for fn in (win.IsWindowVisible, win.IsIconic, win.GetWindowTextLengthW):
    fn.argtypes = [wintypes.HWND]
win.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
win.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]


def window_rect(hwnd):
    """窗口看得见的边框；窗口关了、最小化或隐藏时返回 None。"""
    if not win.IsWindowVisible(hwnd) or win.IsIconic(hwnd):
        return None
    cloaked, r = wintypes.DWORD(), wintypes.RECT()
    dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
    if cloaked.value or dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)):
        return None
    return r.left, r.top, r.right, r.bottom


def list_windows():
    """从最前到最后列出普通窗口：[(句柄, 边框)]。只看位置，不读标题和内容。"""
    found = []

    def visit(hwnd, _):
        pid, cls = wintypes.DWORD(), ctypes.create_unicode_buffer(64)
        win.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != os.getpid() and win.GetWindowTextLengthW(hwnd):
            win.GetClassNameW(hwnd, cls, 64)
            rect = window_rect(hwnd)
            if rect and cls.value not in ("Progman", "WorkerW") and rect[2] - rect[0] > 150 and rect[3] - rect[1] > 60:
                found.append((hwnd, rect))
        return True

    win.EnumWindows(ENUM(visit), 0)
    return found


def prepare(root):
    """透明、无边框、置顶。"""
    ctypes.windll.winmm.timeBeginPeriod(1)    # 系统定时器默认 15.6 毫秒一格，不调细画面只有 20 来帧
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-transparentcolor", KEY)


def button_style(main):
    return {"relief": "flat", "bg": "#D97757" if main else "#EFE4D8", "fg": "white" if main else "#1A1A1A"}


def only_one():
    """只允许开一只。返回值要留着，程序退出时自动解锁。"""
    mutex = kernel32.CreateMutexW(None, False, "ClawdDesktopPet")
    return mutex if kernel32.GetLastError() != 183 else None
