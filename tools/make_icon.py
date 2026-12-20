"""用程序自己的色块画图标，生成 clawd.ico（需要 Pillow）。"""
import sys
from PIL import Image, ImageDraw

BODY, EYE = "#D97757", "#1A1A1A"
im = Image.new("RGBA", (256, 256))
d = ImageDraw.Draw(im)
U = 15
X, Y = 256 // 2 - 9 * U, 60
for x, y, w, h, c in [(3, 0, 12, 7, BODY), (1, 3, 2, 2, BODY), (15, 3, 2, 2, BODY), (5, 2, 1, 2, EYE), (12, 2, 1, 2, EYE),
                      *[(x, 7, 1, 2, BODY) for x in (4, 6, 11, 13)]]:
    d.rectangle((X + x * U, Y + y * U, X + (x + w) * U - 1, Y + (y + h) * U - 1), fill=c)
im.save(sys.argv[1] if len(sys.argv) > 1 else "clawd.ico", sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256)])
