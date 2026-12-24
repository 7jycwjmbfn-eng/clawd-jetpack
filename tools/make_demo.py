"""生成 README 里的动图：在虚拟桌面上跑真实的动作逻辑，不截取真实屏幕（需要 Pillow）。"""
import importlib.util
import os
import random
import sys
import tempfile
from importlib.machinery import SourceFileLoader

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["CLAWD_HOME"] = os.path.join(tempfile.gettempdir(), "clawd-demo")
sys.path.insert(0, ROOT)
loader = SourceFileLoader("clawd", os.path.join(ROOT, "clawd.pyw"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("clawd", loader))
loader.exec_module(m)
W, H, BAR = 760, 430, 34
FONT = ImageFont.truetype("msyh.ttc", 15)
SMALL = ImageFont.truetype("msyh.ttc", 12)
random.seed(4)


class Canvas:
    """把 tkinter 的画图调用转成 Pillow。"""
    def begin(self, draw, x, y):
        self.d, self.x, self.y = draw, x, y

    def at(self, p):
        return [v + (self.x if i % 2 == 0 else self.y) for i, v in enumerate(p)]

    def delete(self, *_): pass
    def config(self, **_): pass

    def create_rectangle(self, a, b, c, d, fill, width):
        if c > a and d > b:
            x0, y0, x1, y1 = self.at((a, b, c, d))
            self.d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=fill)

    def create_polygon(self, *p, fill, width):
        self.d.polygon(self.at(p), fill=fill)

    def create_line(self, *p, fill, width):
        self.d.line(self.at(p), fill=fill, width=width)

    def create_oval(self, *p, outline, width):
        self.d.ellipse(self.at(p), outline=outline, width=width)

    def create_text(self, x, y, text, fill, font):
        self.d.text(self.at((x, y)), text, fill=fill, font=ImageFont.truetype("consolab.ttf", abs(font[1])), anchor="mm")


wins = {1: [300, 190, 700, 372]}
m.work_area = lambda: (0, 0, W, H - BAR)
m.window_rect = lambda h: tuple(wins[h]) if h in wins else None
m.list_windows = lambda: [(h, tuple(r)) for h, r in wins.items()]
m.away_seconds = lambda: 0
m.fullscreen = lambda: False
m.Clawd.greet = m.Clawd.chatter = m.Clawd.save = lambda self: None
state = {"agent": None}
m.read_agents = lambda: (state["agent"], [])
c = m.Clawd()
c.root.withdraw()
c.root.after = lambda *a: None
c.root.geometry = lambda *a: None
c.root.attributes = lambda *a: None
c.cv = Canvas()
c.cv.begin(ImageDraw.Draw(Image.new("RGB", (W, H))), 0, 0)   # tick 自己会先画一次，垫个底
c.gaze = lambda: (0, 0)
c.talk = lambda *a: None
c.lazy.set(True)
c.size.set(7)
c.set_size()
c.x, c.y = 60.0, float(H - BAR - c.foot)
words, frames = ["", 0], []


def shot():
    im = Image.new("RGB", (W, H), "#24405E")
    d = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in wins.values():
        d.rectangle((x0, y0, x1, y1), fill="#F4F1EC")
        d.rectangle((x0, y0, x1, y0 + 26), fill="#DDD6CC")
        for i, col in enumerate(("#E0796B", "#E8BF5A", "#7DB87F")):
            d.ellipse((x1 - 20 - i * 18, y0 + 8, x1 - 10 - i * 18, y0 + 18), fill=col)
        for i, w in enumerate((210, 300, 170, 260)):
            d.rectangle((x0 + 22, y0 + 52 + i * 26, x0 + 22 + w, y0 + 60 + i * 26), fill="#D8D2C8")
    d.rectangle((0, H - BAR, W, H), fill="#16283C")
    for i in range(6):
        d.rounded_rectangle((W // 2 - 90 + i * 32, H - BAR + 8, W // 2 - 72 + i * 32, H - 8), 4, fill="#35516F")
    c.cv.begin(d, int(c.x), int(c.y))
    c.draw()
    if words[1] > 0:
        tw = d.textlength(words[0], font=FONT)
        bx = min(max(c.x + c.w / 2 - tw / 2 - 10, 4), W - tw - 24)
        by = max(4, c.y - 22)
        d.rectangle((bx, by, bx + tw + 20, by + 30), fill="#FFF8F0", outline="#D97757", width=2)
        d.text((bx + 10, by + 4), words[0], font=FONT, fill="#3D2B24")
        words[1] -= 1
    d.text((8, 6), "Clawd Jetpack · 动作演示", font=SMALL, fill="#8FA6BF")
    return im


def run(n, each=None, until=None):
    for i in range(n):
        if each:
            each(i)
        c.left = max(c.left, 50)          # 不让它自己换动作
        c.step()
        frames.append(shot())
        if until and until():
            break


def say(text, n=60):
    words[:] = [text, n]


def move(i):
    for r in (0, 2):
        wins[1][r] -= 3


c.act("wave", 50)
say("你好呀！", 45)
run(45)
say("点火！", 40)
r = tuple(wins[1])
c.launch(1, r, 560)
run(160, until=lambda: c.mode is None)
run(12)
say("窗口动，我也动", 60)
run(50, each=move)
c.wear("牛仔帽", "", "牛仔领巾")
run(16)
c.act("lasso", 400)
say("驾！", 40)
run(60)
state["agent"] = "work"
say("Claude Code 干活中…", 60)
run(60)
state["agent"] = "done"
say("Claude Code · 项目 搞定啦！", 60)
run(60)
state["agent"] = None
run(10)
say("开伞！", 40)
c.bail()
run(170, until=lambda: c.mode is None)
run(25)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "demo.gif")
os.makedirs(os.path.dirname(out), exist_ok=True)
pick = [f.quantize(64, dither=Image.Dither.NONE) for f in frames[::2]]
pick[0].save(out, save_all=True, append_images=pick[1:], duration=66, loop=0, optimize=True)
if len(sys.argv) > 2:                     # 抽几帧拼图，方便检查
    s = [frames[i * (len(frames) - 1) // 11] for i in range(12)]
    sheet = Image.new("RGB", (W * 4 // 2, H * 3 // 2))
    for i, f in enumerate(s):
        sheet.paste(f.resize((W // 2, H // 2)), (i % 4 * W // 2, i // 4 * H // 2))
    sheet.save(sys.argv[2])
print(len(frames), os.path.getsize(out) // 1024, "KB")
