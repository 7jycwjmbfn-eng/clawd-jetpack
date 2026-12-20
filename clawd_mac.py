"""macOS 的系统功能。和 clawd_windows.py 提供同样的名字，只用标准库。

窗口位置来自 CGWindowList，只读编号、位置和所属进程，不读标题和画面，所以不需要录屏权限。
"""
import ctypes
import fcntl
import os
import platform
import plistlib
import sys
import time
from ctypes import POINTER, byref, c_bool, c_char_p, c_double, c_int32, c_int64, c_long, c_uint32, c_ulong, c_void_p

import clawd_agents as agents

KEY = "systemTransparent"
FONT, FONT_SIZE, MONO = "PingFang SC", 13, "Menlo"
MENU_CLICKS = ("<Button-2>", "<Button-3>", "<Control-Button-1>")
BOOT_FILE = os.path.join(agents.USER, "Library", "LaunchAgents", "io.github.clawd-jetpack.plist")


class Rect(ctypes.Structure):
    _fields_ = [(n, c_double) for n in "xywh"]


CG = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
CF = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
OBJC = ctypes.CDLL("/usr/lib/libobjc.dylib")


def declare(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args
    return fn


idle_time = declare(CG, "CGEventSourceSecondsSinceLastEventType", c_double, c_int32, c_uint32)
copy_windows = declare(CG, "CGWindowListCopyWindowInfo", c_void_p, c_uint32, c_uint32)
to_rect = declare(CG, "CGRectMakeWithDictionaryRepresentation", c_bool, c_void_p, POINTER(Rect))
main_display = declare(CG, "CGMainDisplayID", c_uint32)
display_bounds = declare(CG, "CGDisplayBounds", Rect, c_uint32)
count = declare(CF, "CFArrayGetCount", c_long, c_void_p)
item = declare(CF, "CFArrayGetValueAtIndex", c_void_p, c_void_p, c_long)
lookup = declare(CF, "CFDictionaryGetValue", c_void_p, c_void_p, c_void_p)
number = declare(CF, "CFNumberGetValue", c_bool, c_void_p, c_long, c_void_p)
truth = declare(CF, "CFBooleanGetValue", c_bool, c_void_p)
release = declare(CF, "CFRelease", None, c_void_p)
get_class = declare(OBJC, "objc_getClass", c_void_p, c_char_p)
selector = declare(OBJC, "sel_registerName", c_void_p, c_char_p)
W_ID, W_PID, W_LAYER, W_ALPHA, W_BOUNDS, W_SHOWN = (
    c_void_p.in_dll(CG, "kCGWindow" + n) for n in ("Number", "OwnerPID", "Layer", "Alpha", "Bounds", "IsOnscreen"))


def send(obj, name, *args, result=c_void_p, types=()):
    """调用 Objective-C 方法。Intel 芯片上返回大结构体要走另一个入口。"""
    stret = result is Rect and platform.machine() == "x86_64"
    address = ctypes.cast(OBJC.objc_msgSend_stret if stret else OBJC.objc_msgSend, c_void_p).value
    return ctypes.CFUNCTYPE(result, c_void_p, c_void_p, *types)(address)(obj, selector(name.encode()), *args)


def prepare(root):
    """透明、无边框、置顶，不占程序坞，切换桌面时跟着走。"""
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-transparent", True)
    root.config(bg=KEY)
    root.update_idletasks()
    app = send(get_class(b"NSApplication"), "sharedApplication")
    send(app, "setActivationPolicy:", 1, types=(c_long,), result=c_bool)
    windows = send(app, "windows")
    for i in range(send(windows, "count", result=c_ulong)):
        send(send(windows, "objectAtIndex:", i, types=(c_ulong,)), "setCollectionBehavior:", 1, types=(c_ulong,), result=None)


def button_style(main):
    """Mac 的按钮是系统样式，改不了底色，硬设白字会看不见。"""
    return {"highlightbackground": "#FFF8F0", "default": "active" if main else "normal"}


def away_seconds():
    """键盘鼠标已经多久没动。"""
    return idle_time(0, 0xFFFFFFFF)


area = (0, None)


def work_area():
    """主屏去掉菜单栏和程序坞后的区域。每秒最多问系统一次。"""
    global area
    if area[1] is None or not 0 <= time.monotonic() - area[0] < 1:
        screen = send(send(get_class(b"NSScreen"), "screens"), "objectAtIndex:", 0, types=(c_ulong,))
        full, v = send(screen, "frame", result=Rect), send(screen, "visibleFrame", result=Rect)
        # 系统的原点在左下角，换成左上角
        area = time.monotonic(), (int(v.x), int(full.h - v.y - v.h), int(v.x + v.w), int(full.h - v.y))
    return area[1]


def windows(option, wid=0):
    """[(编号, 进程, 层级, 透明度, 在不在屏幕上, 边框)]，从最前到最后。"""
    found, info = [], copy_windows(option, wid)
    if not info:
        return found
    try:
        for i in range(count(info)):
            d, values = item(info, i), []
            for key in (W_ID, W_PID, W_LAYER):
                v, ref = c_int64(), lookup(d, key)
                values.append(v.value if ref and number(ref, 4, byref(v)) else -1)
            alpha, ref = c_double(1), lookup(d, W_ALPHA)
            if ref:
                number(ref, 6, byref(alpha))
            shown, r, ref = lookup(d, W_SHOWN), Rect(), lookup(d, W_BOUNDS)
            if ref and to_rect(ref, byref(r)):
                found.append((*values, alpha.value, bool(shown and truth(shown)),
                              (int(r.x), int(r.y), int(r.x + r.w), int(r.y + r.h))))
    finally:
        release(info)
    return found


def window_rect(wid):
    """窗口的边框；窗口关了、最小化或在别的桌面时返回 None。"""
    return next((w[5] for w in windows(8, wid) if w[0] == wid and w[4]), None)


def list_windows():
    """从最前到最后列出普通窗口：[(编号, 边框)]。"""
    me = os.getpid()
    return [(wid, r) for wid, pid, layer, alpha, _, r in windows(1 | 16)
            if layer == 0 and pid != me and alpha > 0.05 and r[2] - r[0] > 150 and r[3] - r[1] > 60]


def fullscreen():
    """最前面的窗口铺满了整个主屏。"""
    b = display_bounds(main_display())
    return any(r == (int(b.x), int(b.y), int(b.x + b.w), int(b.y + b.h)) for _, r in list_windows()[:1])


def autostart(on=None):
    """不传参数是查询，传 True / False 是打开或关闭登录时自启。"""
    if on:
        if "/AppTranslocation/" in sys.executable:     # 没移出下载文件夹时，系统会从临时位置运行
            raise OSError("先把程序拖进“应用程序”文件夹")
        me = [sys.executable] if agents.FROZEN else [sys.executable, os.path.join(agents.HERE, "clawd.pyw")]
        os.makedirs(os.path.dirname(BOOT_FILE), exist_ok=True)
        with open(BOOT_FILE, "wb") as f:
            plistlib.dump({"Label": "io.github.clawd-jetpack", "ProgramArguments": me, "RunAtLoad": True}, f)
    elif on is False and os.path.exists(BOOT_FILE):
        os.remove(BOOT_FILE)
    return os.path.exists(BOOT_FILE)


def only_one():
    """只允许开一只。返回值要留着，程序退出时自动解锁。"""
    os.makedirs(agents.HOME, exist_ok=True)
    lock = open(os.path.join(agents.HOME, "running.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock
    except OSError:
        return None
