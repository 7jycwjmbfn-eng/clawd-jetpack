"""把所有表演画成一张动图，不截取真实屏幕（需要 Pillow）。

用法：python tools/make_tricks.py [输出.gif] [逐帧检查用的拼图.png]
"""
import importlib.util
import os
import sys
import tempfile
from importlib.machinery import SourceFileLoader

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["CLAWD_HOME"] = os.path.join(tempfile.gettempdir(), "clawd-tricks")
sys.path.insert(0, ROOT)
loader = SourceFileLoader("clawd", os.path.join(ROOT, "clawd.pyw"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("clawd", loader))
loader.exec_module(m)
FONT = ImageFont.truetype("msyh.ttc", 13)
PX, COLS = 6, 7


class Canvas:
    """把 tkinter 的画图调用转成 Pillow。"""
    def __init__(self, draw, x, y):
        self.d, self.x, self.y = draw, x, y

    def at(self, p):
        return [v + (self.x if i % 2 == 0 else self.y) for i, v in enumerate(p)]

    def delete(self, *_): pass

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


m.Clawd.tick = m.Clawd.greet = m.Clawd.save = lambda self: None
c = m.Clawd()
c.root.withdraw()
c.px = PX
c.w, c.h = m.COLS * PX, m.ROWS * PX
c.gaze = lambda: (0, 0)
c.lazy.set(True)
c.dir = 1
CW, CH = c.w + 24, c.h + 22
# (标题, 状态, 画法, 帧数, 是不是 AI 状态)
SHOW = [(name, code, 0, n, False) for code, (name, n) in m.TRICKS.items()]
SHOW += [(name, code, 0, m.tricks.FIDGETS[code], False) for code, name in (("look", "张望"), ("yawn", "打哈欠"), ("snap", "夹夹"))]
SHOW += [(name, s, style, 120, True) for name, s, style in (
    ("干活：敲电脑", "work", 0), ("干活：打铁", "work", 1), ("干活：写字", "work", 2),
    ("思考：沙漏", "think", 1), ("思考：灯泡", "think", 2), ("完成：奖杯", "done", 1), ("完成：彩纸", "done", 0))]


def cell(im, x, y, item, f):
    name, s, style, n, agent = item
    d = ImageDraw.Draw(im)
    d.rectangle((x + 2, y + 2, x + CW - 3, y + CH - 3), fill="#2D4C6E")
    d.rectangle((x + 2, y + 2 + m.GROUND * PX, x + CW - 3, y + CH - 3), fill="#1B3049")
    c.t, c.state, c.agent, c.style, c.left = f, s, s if agent else None, style, n - f % n
    c.cv = Canvas(d, x + 12, y + 2)
    c.draw()
    d.text((x + CW / 2, y + CH - 14), name, font=FONT, fill="#DCE6F2", anchor="mm")


rows = -(-len(SHOW) // COLS)
frames = []
for f in range(0, 330, 3):
    im = Image.new("RGB", (CW * COLS, CH * rows), "#24405E")
    for i, item in enumerate(SHOW):
        cell(im, i % COLS * CW, i // COLS * CH, item, f)
    frames.append(im)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "tricks.gif")
pal = frames[len(frames) // 2].quantize(128)
pick = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
pick[0].save(out, save_all=True, append_images=pick[1:], duration=100, loop=0, optimize=True)
if len(sys.argv) > 2:                         # 每个新动作抽 8 帧
    new = [i for i in SHOW if i[1] in m.tricks.FRONT or i[1] in m.tricks.LOOK or i[4]]
    sheet = Image.new("RGB", (CW * 16, CH * -(-len(new) // 2)))
    for i, item in enumerate(new):
        for j in range(8):
            cell(sheet, (i % 2 * 8 + j) * CW, i // 2 * CH, item, int((j + 0.5) * item[3] / 8))
    sheet.save(sys.argv[2])
print(len(SHOW), "个动作", os.path.getsize(out) // 1024, "KB")
