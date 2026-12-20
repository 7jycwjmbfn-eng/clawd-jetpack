"""在真实桌面上跑一遍：跳上别的程序的窗口、跟着走、跳伞、点击和拖动。会短暂占用屏幕和鼠标。

运行：python tests/live_check.py <放截图的文件夹>
"""
import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import traceback
from types import SimpleNamespace as Event

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(sys.argv[1])
TEMP = tempfile.mkdtemp()
os.environ["CLAWD_TEST_USER"], os.environ["CLAWD_HOME"] = TEMP, os.path.join(TEMP, ".clawd")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, ROOT)
from importlib.machinery import SourceFileLoader  # noqa: E402
import importlib.util  # noqa: E402

loader = SourceFileLoader("clawd", os.path.join(ROOT, "clawd.pyw"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("clawd", loader))
loader.exec_module(m)
MAC = sys.platform == "darwin"
bad = []


def check(name, ok, info=""):
    print("通过" if ok else "失败", name, info, flush=True)
    if not ok:
        bad.append(name)


other = subprocess.Popen([sys.executable, "-c", """
import tkinter as tk, sys, threading
r = tk.Tk(); r.title("clawd-test"); r.geometry("500x200+300+400"); r.configure(bg="#88aacc")
def rd():
    for l in sys.stdin: r.after(0, lambda l=l: exec(l))
threading.Thread(target=rd, daemon=True).start(); r.mainloop()"""], stdin=subprocess.PIPE, text=True)


def tell(code):
    other.stdin.write(code + "\n")
    other.stdin.flush()


time.sleep(4)
wins = m.list_windows()
print("系统", sys.version, "Tk", tk.TkVersion, "可用区域", m.work_area(), "空闲", m.away_seconds(), "全屏", m.fullscreen())
print("窗口", wins)
c = m.Clawd()
r = c.root
print("Tk 补丁号", r.tk.call("info", "patchlevel"))
r.report_callback_exception = lambda *a: (bad.append("回调报错"), traceback.print_exception(*a))
m.away_seconds = lambda: 0
c.lazy.set(True)


def pump(sec, until=None):
    end = time.time() + sec
    while time.time() < end and not (until and until()):
        r.update()
        time.sleep(0.005)


def snap(name):
    r.update()
    print("截图", name, c.mode, int(c.x), int(c.y), "在窗口上" if c.perch else "", flush=True)
    if MAC:
        subprocess.run(["screencapture", "-x", os.path.join(OUT, name + ".png")])


try:
    pump(2.5)
    check("首次面板弹出", bool(c.panel and c.panel.winfo_exists()))
    snap("1-panel")
    c.panel.destroy()
    mine = [w for w in wins if w[1][2] - w[1][0] == 500 or abs(w[1][2] - w[1][0] - 500) < 20]
    check("找到测试窗口", bool(mine), mine)
    hwnd = mine[0][0]
    spot = next((w for w in c.ledges() if w[0] == hwnd), None)
    check("窗口顶边能站", bool(spot))
    c.launch(hwnd, spot[1], spot[2][len(spot[2]) // 2])
    pump(1)
    snap("2-jet")
    pump(12, lambda: c.mode is None)
    check("落在窗口上", bool(c.perch and c.perch[0] == hwnd))
    snap("3-perch")
    tell("r.geometry('+380+460')")
    pump(1.5)
    rect = m.window_rect(hwnd)
    check("窗口移动时跟着走", bool(c.perch) and abs(c.y + c.foot - rect[1]) < 3, rect)
    c.wear("牛仔帽", "", "")
    pump(1)
    snap("4-moved-hat")
    c.act("guitar", 900)
    pump(2)
    snap("5-trick")
    tell("r.iconify()")
    pump(1.5)
    check("窗口最小化后离开", c.perch is None or c.perch[0] != hwnd)
    snap("6-chute")
    pump(20, lambda: c.mode is None)
    check("落地", c.mode is None)
    tell("r.deiconify()")
    pump(1.5)
    t = time.time()
    for _ in range(50):
        m.list_windows()
    print("列窗口耗时 %.2f 毫秒" % ((time.time() - t) * 20))
    for size in (4, 11, 7):
        c.size.set(size)
        c.set_size()
        pump(0.4)
    if MAC:                                  # 真实鼠标事件：点一下、拖一下、右键
        import ctypes
        from ctypes import c_double, c_int32, c_uint32, c_void_p

        class Point(ctypes.Structure):
            _fields_ = [("x", c_double), ("y", c_double)]
        CG = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        CG.CGEventCreateMouseEvent.restype = c_void_p
        CG.CGEventCreateMouseEvent.argtypes = [c_void_p, c_uint32, Point, c_uint32]
        CG.CGEventPost.argtypes = [c_uint32, c_void_p]

        def mouse(kind, x, y, button=0):
            CG.CGEventPost(0, CG.CGEventCreateMouseEvent(None, kind, Point(x, y), button))
            pump(0.08)
        seen = []
        for seq in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
            c.cv.bind(seq, lambda e, seq=seq: seen.append(seq), add="+")
        post = c.menu.tk_popup
        c.menu.tk_popup = lambda *a: seen.append("menu")
        r.bind_all("<ButtonPress>", lambda e: print("收到按键", e.num, e.state, e.x, e.y, flush=True))
        pump(1, lambda: c.mode is None)
        x, y = c.x + c.w / 2, c.y + c.foot - 4 * c.px
        mouse(5, x, y)
        mouse(1, x, y)
        mouse(2, x, y)
        pump(0.5)
        check("真实点击能收到", "<ButtonPress-1>" in seen and "<ButtonRelease-1>" in seen, seen)
        pump(3, lambda: c.mode is None)
        x, y = c.x + c.w / 2, c.y + c.foot - 4 * c.px
        seen.clear()
        mouse(1, x, y)
        for k in range(1, 11):
            mouse(6, x - 10 * k, y - 25 * k)
        snap("7-drag")
        check("真实拖动跟手", c.moved and abs(c.x + c.w / 2 - (x - 100)) < 5, (c.x + c.w / 2, x - 100))
        mouse(2, x - 100, y - 250)
        pump(0.8)
        snap("8-release")
        pump(15, lambda: c.mode is None)
        x, y = c.x + c.w / 2, c.y + c.foot - 4 * c.px
        seen.clear()
        print("右键前", c.mode, c.x, c.y, x, y, m.list_windows())
        mouse(5, x, y)
        mouse(3, x, y, 1)
        mouse(4, x, y, 1)
        pump(0.5)
        check("真实右键能收到", "menu" in seen, seen)
        import clawd_mac as mac
        top = tk.Toplevel(r)
        top.geometry("300x200+40+80")
        pump(0.8)
        for where, (px, py) in (("普通窗口", (190, 200)), ("螃蟹", (x, y))):
            print("对照", where, flush=True)
            mouse(5, px, py)
            mouse(3, px, py, 1)
            print("系统报告按键", mac.send(mac.get_class(b"NSEvent"), "pressedMouseButtons", result=ctypes.c_ulong),
                  "指针", r.winfo_pointerxy(), flush=True)
            mouse(4, px, py, 1)
            pump(0.3)
        top.destroy()
        seen.clear()
        CG.CGEventSetFlags.argtypes = [c_void_p, ctypes.c_uint64]
        for kind in (1, 2):                  # 按住 Control 点左键
            e = CG.CGEventCreateMouseEvent(None, kind, Point(x, y), 0)
            CG.CGEventSetFlags(e, 0x40000)
            CG.CGEventPost(0, e)
            pump(0.1)
        pump(0.5)
        check("Control 加点击能收到", "menu" in seen, seen)
        # 菜单弹着的时候主循环停着，另开进程截图，再点一下空白处关掉
        closer = subprocess.Popen([sys.executable, "-c", """
import ctypes, subprocess, sys, time
class P(ctypes.Structure): _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]
CG = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
CG.CGEventCreateMouseEvent.restype = ctypes.c_void_p
CG.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, P, ctypes.c_uint32]
CG.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
time.sleep(2)
subprocess.run(["screencapture", "-x", sys.argv[1]])
for k in (5, 1, 2):
    CG.CGEventPost(0, CG.CGEventCreateMouseEvent(None, k, P(200, 120), 0)); time.sleep(.2)
""", os.path.join(OUT, "8-menu.png")])
        c.menu.tk_popup = post
        c.popup(Event(x_root=int(x), y_root=int(y)))
        pump(0.5)
        closer.wait()
        check("菜单关掉后还活着", True)
    for k in m.TRICKS:
        c.mode = None
        c.perform(k, True)
        pump(0.2)
    c.say("测试气泡", 3000)
    pump(0.5)
    snap("9-bubble")
    check("开机启动开关", m.autostart(True) is True and m.autostart(False) is False) if MAC else None
    c.quit()
except Exception:
    traceback.print_exc()
    bad.append("中途出错")
    snap("crash")
finally:
    other.kill()
print("结果：", "全部通过" if not bad else f"失败 {bad}")
sys.exit(bool(bad))
