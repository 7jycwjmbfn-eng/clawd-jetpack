"""Clawd 的新表演和闲着时的小动作。

每个动作是一个函数 (c, t, k, top)：c 是主程序，t 是总帧数，k 是进度 0~1，top 是头顶所在的行。
单位都是格，画布 18×22，身体占 3~15，脚底在第 17 行。两眼中间 7~11 是空的，可以放东西。
FRONT 画在身体前面，BACK 画在身体后面，POSE 让整个身体挪动或翻转，LOOK 决定眼神。
"""
import math

import clawd_skate
from clawd_motion import beat, ease

GOLD, RED, CREAM, DARK, BLUE, GREEN, PINK = "#F2C14E", "#D63B4B", "#FFF8F0", "#2B2B33", "#5B8DEF", "#5FB58A", "#E8456B"
WOOD, BODY = "#8A5A33", "#D97757"
GROUND = 17
CONFETTI = (BLUE, GOLD, GREEN, PINK)

# 闲着时的小动作：代号 -> 多少帧。不进菜单，也不说话
FIDGETS = {"look": 80, "yawn": 70, "snap": 60}


def hand(c, x, y):
    c.box(*c.rig.hand(x, y), 2, 2, BODY)


def rise(c, mouth, up, parts):
    """从容器口冒出来：parts 的 y 从冒出物顶端算，口以下的部分不画。"""
    for x, y, w, h, color in parts:
        y += mouth - up
        h = min(h, mouth - y)
        if h > 0:
            c.box(x, y, w, h, color)


def arc(cx, cy, rx, ry, a0, a1, n=16):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * rx, cy + math.sin(a0 + (a1 - a0) * i / n) * ry) for i in range(n + 1)]


# ---------- 跳绳、呼啦圈、滑板、后空翻 ----------
def rope_line(c, t, top, front):
    a = t * math.tau / 24
    if (math.sin(a) > 0) != front:
        return
    y = 12.5
    low = math.cos(a)                         # 1 在脚下，-1 在头顶
    dip = low * (GROUND - y - 0.2 if low > 0 else y - 0.6)
    c.line([(1.5 + 15 * i / 12, y + dip * math.sin(math.pi * i / 12) ** 0.6) for i in range(13)], BLUE)


def rope(c, t, k, top):
    rope_line(c, t, top, True)
    hand(c, 0.6, 11.5)
    hand(c, 15.4, 11.5)


def hula_ring(t, front):
    cx = 9 - math.sin(t / 5) * 0.9
    return arc(cx, 14 + math.cos(t / 5) * 0.4, 7.9, 1.3, 0 if front else math.pi, math.pi if front else math.tau)


def hula(c, t, k, top):
    pts = hula_ring(t, True)
    c.line(pts, PINK, 0.7)
    for i in range(t // 3 % 4, 16, 4):        # 亮条跟着转
        c.line(pts[i:i + 2], GOLD, 0.7)


def skate(c, t, k, top):
    y = 15.7 - ollie(t)
    c.box(2.5, y, 13, 0.6, "#3B6FB5")
    c.box(1.7, y - 0.4, 1, 0.6, "#3B6FB5")
    c.box(15.3, y - 0.4, 1, 0.6, "#3B6FB5")
    for x in (4, 12.8):
        c.box(x, y + 0.6, 1.2, 0.7, DARK)
        c.box(x + 0.2 + t // 3 % 2 * 0.4, y + 0.8, 0.4, 0.3, CREAM)
    for i in range(3):                        # 身后的风线
        w = 0.8 + (t // 3 + i) % 3 * 0.5
        c.box(0.1 if c.dir > 0 else 17.9 - w, 9 + i * 2.2, w, 0.3, "#C9D6E8")


def ollie(t):
    u = t % 75 / 22
    return 3 * math.sin(math.pi * u) if u < 1 else 0


def flip_pose(c, t, k):
    u = (k * 2 % 1 - 0.15) / 0.6              # 连翻两个，每个前后都站稳一下
    if not 0 < u < 1:
        return 0, 0, 0
    return 0, -4.5 * math.sin(math.pi * u), ease(u) * 4


# ---------- 雪橇、赛车、坐云、打坐、街舞、草裙舞 ----------
def side(c, x, w):
    """按朝右画的横坐标，朝左时镜像过去。"""
    return x if c.dir > 0 else 18 - x - w


def sled(c, t, k, top):
    snow(c, t)
    y = GROUND - 1.9 - sled_bump(t)
    c.box(2, y, 14, 0.8, "#B5703C")
    c.box(2, y + 0.3, 14, 0.2, WOOD)
    for x in (4, 12.6):
        c.box(x, y + 0.8, 0.6, 0.7, "#7C8694")
    c.box(1.6, y + 1.5, 14.6, 0.4, RED)
    c.box(side(c, 16.2, 0.5), y + 0.2, 0.5, 1.4, RED)
    c.box(side(c, 15.4, 1), y - 0.2, 1, 0.5, RED)
    for i in range(5):
        u = (t / 12 + i / 5) % 1
        size = 1.1 * (1 - u) + 0.2
        c.box(side(c, 2 - u * 2, size), GROUND - size - u * (1 + i % 3), size, size, "#FFFFFF")


def sled_bump(t):
    u = t % 50 / 14
    return 1.8 * math.sin(math.pi * u) if u < 1 else 0


def car(c, t, k, top):
    def part(x, y, w, h, color):
        c.box(side(c, x, w), y, w, h, color)
    shake = beat(t, 3) * 0.2
    y = top + 4.2 + shake
    part(1.2, y + 0.4, 12.2, 3.4, RED)
    part(13.4, y + 1.2, 3.8, 2.6, RED)
    part(1.2, y + 2, 15.4, 0.5, CREAM)
    part(0.1, y - 0.9, 2.6, 0.6, DARK)        # 尾翼
    part(1.2, y - 0.4, 0.6, 1, DARK)
    part(16.8, y + 1.7, 0.6, 0.7, GOLD)
    part(6.4, y + 0.7, 3.2, 2.9, CREAM)
    part(7.7, y + 1.2, 0.7, 1.9, DARK)        # 车号 1
    for x in (2.4, 12.2):
        part(x, GROUND - 3, 3.4, 3, DARK)
        part(x + 1, GROUND - 2, 1.4, 1, "#9AA1AC")
        a = t / 2
        part(x + 1.5 + math.cos(a) * 0.9, GROUND - 1.7 + math.sin(a) * 0.9, 0.5, 0.5, CREAM)
    part(12.6, y - 0.5, 0.5, 1.2, DARK)       # 方向盘
    hand(c, side(c, 11, 2), y - 0.3)
    for i in range(3):
        u = (t / 10 + i / 3) % 1
        part(1 - u, GROUND - 1.2 - u * 2, 0.5 + u * 0.7, 0.5 + u * 0.7, "#C9CED6")


def cloud(c, t, k, top):
    y = 13.6 + math.sin(t / 14) * 0.5
    for x, dy, w, h in ((2.6, 0.2, 4, 2.4), (6, -0.5, 5, 3), (10.6, 0, 4.6, 2.6), (0.6, 1.2, 16.8, 1.8), (2, 2.6, 13.6, 0.8)):
        c.box(x, y + dy, w, h, "#FFFFFF")
    c.box(2, y + 2.8, 13.6, 0.5, "#D5E3F0")
    c.box(0.6, y + 2.4, 1.6, 0.5, "#D5E3F0")
    for i in range(3):                        # 底下飘走的小云絮
        u = (t / 50 + i / 3) % 1
        c.box(side(c, 14 - u * 13, 1.2), y + 3.6 + i % 2 * 0.6, 1.2 * (1 - u) + 0.2, 0.35, "#EAF3FB")


def lift_off(k):
    return min(1, k / 0.12, (1 - k) / 0.08)


def meditate(c, t, k, top):
    up = max(0, lift_off(k))
    w = 11 - up * 4
    c.box(9 - w / 2, GROUND - 0.3, w, 0.3, "#5A4A6B")       # 地上的影子
    dy = POSE["meditate"](c, t, k)[1]
    for x in (4.6, 11.4):                     # 两手搭在腿上
        hand(c, x, top + 5 + dy)
    c.box(3.6, top + 7 + dy, 10.8, 1.4, BODY)               # 盘腿
    c.box(3.6, top + 7 + dy, 10.8, 0.3, "#BF6348")
    for i in range(8):
        a = i * math.tau / 8 + t / 40
        size = 0.4 + 0.4 * abs(math.sin(t / 12 + i))
        c.box(9 + math.cos(a) * 8.3 - size / 2, 9.5 + dy + math.sin(a) * 6.4 - size / 2, size * up, size * up, GOLD)


def breakdance_pose(c, t, k):
    """先踩两步，再贴地转圈，最后倒立定住。"""
    tall = max([0] + [-y for _, y, *_ in c.worn("hat")])    # 倒立时给帽子留地方
    if k < 0.3:
        return math.sin(t / 4) * 0.9, -abs(math.sin(t / 4)) * 0.7, 0
    # 转 6 圈半停在倒立，最后翻回来站好
    turn = 26 * ease((k - 0.3) / 0.38) + 2 * ease((k - 0.92) / 0.07)
    down = (1 - math.cos(turn * math.pi / 2)) / 2             # 倒过来多少
    kick = math.sin(t / 3) * 0.4 if 0.68 < k < 0.92 else 0
    return kick, -tall * down - 3.5 * abs(math.sin(turn * math.pi / 2)), turn


def breakdance(c, t, k, top):
    for i, (x, color) in enumerate(((0.2, BLUE), (15.6, GOLD))):
        c.note(x + math.sin(t / 8 + i) * 0.3, 6 - (t / 9 + i * 3) % 6, color)
    if 0.3 <= k < 0.68:                       # 转圈时的弧线
        for i in range(2):
            a = t / 2.5 + i * math.pi
            c.line(arc(9, 12, 8.4, 4.6, a, a + 0.9, 6), CREAM, 0.3)


def luau(c, t, k, top):
    dx = POSE["luau"](c, t, k)[0]
    for i in range(12):                       # 草裙，下摆甩得更开
        swing = math.sin(t / 5 - 0.7) * 0.9
        x, color = 3 + i + dx, ("#599036", "#7CB456", "#3A6B1D")[i % 3]
        c.box(x, top + 5.6, 1, 1.4, color)
        c.box(x + swing * 0.5, top + 7, 1, 1 + i % 2 * 0.5, color)
    c.box(3 + dx, top + 5.2, 12, 0.6, "#3A6B1D")
    for i in range(6):                        # 花环
        c.box(3.6 + i * 1.9 + dx, top + 4.4 + (0.5 if i in (2, 3) else 0.2 if i in (1, 4) else 0), 1.2, 0.9,
              (PINK, GOLD, CREAM)[i % 3])


# ---------- 打鼓、打游戏、画画 ----------
def drums(c, t, k, top):
    l, r = beat(t, 5) ** 2, beat(t + 5, 5) ** 2             # 两根鼓槌轮流落下
    for i, (x, color) in enumerate(((0.2, BLUE), (15.6, PINK))):
        c.note(x + math.sin(t / 8 + i) * 0.3, 6 - (t / 9 + i * 3) % 6, color)
    for x, hit in ((0, l), (14.4, r)):        # 两片镲
        c.box(x + 1.6, top + 4, 0.4, GROUND - top - 4, "#7C8694")
        c.box(x, top + 3.4 + hit * 0.3, 3.6, 0.5, GOLD)
    kick = beat(t, 5) ** 3 * 0.4
    c.box(5 - kick, top + 4.6, 8 + kick * 2, 4.4, RED)
    c.box(5.8 - kick, top + 5.1, 6.4 + kick * 2, 3.4, CREAM)
    c.box(8.2, top + 6, 1.6, 1.4, GOLD)
    for x, tip, hit in ((2.4, 1, l), (13.6, 17, r)):
        y = top + 0.4 + hit * 2.2
        c.line([(x + 1, y + 1), (tip, y - 1.4 + hit * 2.2)], WOOD, 0.45)
        hand(c, x, y)


def game(c, t, k, top):
    y = top + 4.3 + beat(t, 9) * 0.3
    c.box(3.6, y, 10.8, 4.2, "#4B3B8F")
    c.box(5.8, y + 0.5, 6.4, 3.2, "#1D2B2A")
    f = t // 6 % 8                            # 屏幕里的小飞船打砖块
    ship = 6.2 + abs(t // 5 % 10 - 5)
    c.box(ship, y + 3, 1, 0.4, "#8FE3B0")
    c.box(ship + 0.35, y + 2.7 - f * 0.3, 0.3, 0.4, GOLD)
    for i in range(5):
        if (i + t // 48) % 5:
            c.box(6.3 + i * 1.15, y + 0.8, 0.8, 0.4, CONFETTI[i % 4])
    c.box(4.4, y + 1.4, 0.4, 1.2, CREAM)
    c.box(4, y + 1.8, 1.2, 0.4, CREAM)
    c.box(12.8, y + 1.3, 0.6, 0.6, PINK)
    c.box(13.4, y + 2.1, 0.6, 0.6, GREEN)
    hand(c, 2.2, y + 1.6 + beat(t, 5) * 0.6)
    hand(c, 13.8, y + 2 - beat(t, 4) * 0.6)


PICTURE = [(0, 0, 8, 3.8, "#BFE0F5"), (5.8, 0.4, 1.4, 1.4, GOLD), (0.8, 0.6, 2, 0.6, "#FFFFFF"), (1.4, 0.3, 1, 0.4, "#FFFFFF"),
           (0, 2.6, 8, 1.2, "#7CC48A"), (4.4, 2.2, 3.6, 0.8, "#5FA870"), (2, 1.9, 2.4, 1.1, BODY), (1.6, 2.2, 3.2, 0.4, BODY),
           (2.3, 3, 0.3, 0.4, BODY), (3.8, 3, 0.3, 0.4, BODY), (2.5, 2.1, 0.3, 0.4, DARK), (3.6, 2.1, 0.3, 0.4, DARK)]


def paint(c, t, k, top):
    x, y = 8.8, top + 4
    for lx in (x + 0.8, x + 6.8):
        c.box(lx, y + 4, 0.6, GROUND - y - 4, WOOD)
    c.box(x - 0.3, y - 0.3, 8.8, 4.5, WOOD)
    c.box(x + 0.1, y, 8, 3.8, "#FFFFFF")
    n = min(len(PICTURE), int(k * 1.25 * len(PICTURE)))
    for px, py, w, h, color in PICTURE[:n]:
        c.box(x + 0.1 + px, y + py, w, h, color)
    if n < len(PICTURE):                      # 笔尖停在正在画的那一块上
        px, py, w, h, color = PICTURE[n]
        bx = x + px + w / 2 + math.sin(t / 3) * min(w / 2, 1.2)
        by = y + py + h / 2
    else:
        bx, by, color = 7.6, top + 5.4, BODY
    c.line([(bx - 2.2, by + 1.6), (bx, by)], WOOD, 0.45)
    c.box(bx - 0.3, by - 0.3, 0.7, 0.7, color)
    hand(c, bx - 3.6, by + 0.9)
    c.box(0.4, top + 4.6, 3.4, 2, "#C99A62")  # 调色板
    for i, color in enumerate((RED, GOLD, BLUE)):
        c.box(0.7 + i, top + 4.9 + i % 2 * 0.6, 0.7, 0.7, color)
    hand(c, 1.6, top + 6)


# ---------- 钓鱼、变魔术、堆雪人、拆礼物、放烟花 ----------
def fish(c, t, k, top):
    caught = k > 0.72
    pull = math.sin(t / 2) * 0.4 if 0.6 < k <= 0.72 else 0
    tip = (16.6, top - (4 if not 0.6 < k <= 0.72 else 2.6) + pull)
    c.box(14.2, GROUND - 0.7, 3.8, 0.7, "#4A90C8")          # 一小汪水
    c.box(14.8 + beat(t, 12) * 0.8, GROUND - 0.6, 1.4, 0.25, "#BFE0F5")
    hand(c, 1, top + 3)
    if caught:
        y = top - 1.2 + math.sin(t / 5) * 0.3
        flap = beat(t, 4) * 0.6
        c.line([tip, (16.6, y)], CREAM, 0.2)
        c.box(15.6, y, 2, 3, BLUE)
        c.box(16, y + 0.6, 0.5, 0.5, DARK)
        c.box(15.9, y + 1.6, 1.4, 0.4, "#BFE0F5")
        c.box(15.2 + flap, y + 3, 1, 0.8, BLUE)
        c.box(17 - flap, y + 3, 1, 0.8, BLUE)
    else:
        y = GROUND - 1.5 + (abs(pull) + 0.4 if pull else math.sin(t / 10) * 0.2)
        c.line([tip, (16.6, y)], CREAM, 0.2)
        c.box(16.1, y, 1, 0.5, RED)
        c.box(16.1, y + 0.5, 1, 0.4, CREAM)
    c.line([(13.4, top + 6), tip], WOOD, 0.5)
    hand(c, 12.6, top + 5)


RABBIT = [(7.5, 0, 0.9, 2.2, "#FFFFFF"), (9.6, 0, 0.9, 2.2, "#FFFFFF"), (7.8, 0.4, 0.3, 1.6, "#F2A9BC"),
          (9.9, 0.4, 0.3, 1.6, "#F2A9BC"), (7, 2, 4, 3, "#FFFFFF"), (7.7, 2.9, 0.5, 0.7, DARK), (9.8, 2.9, 0.5, 0.7, DARK),
          (8.7, 3.6, 0.6, 0.4, "#F2A9BC")]


def magic(c, t, k, top):
    mouth = top + 5.6
    up = min(1, max(0, (k - 0.4) / 0.15)) * 5 + (beat(t, 8) * 0.4 if k > 0.55 else 0)
    if k > 0.4:
        rise(c, mouth, up, RABBIT)
    c.box(5, mouth, 8, 0.7, DARK)
    c.box(6, mouth + 0.7, 6, GROUND - mouth - 0.7, DARK)
    c.box(6, mouth + 1.2, 6, 0.8, RED)
    hand(c, 1, top + 3)
    a = math.sin(t / 5) * 1.2 if k < 0.45 else 0            # 挥魔法棒
    c.line([(15.6, top + 3.4), (15 + a, top - 0.6)], DARK, 0.5)
    c.box(14.7 + a, top - 1, 0.7, 0.8, CREAM)
    hand(c, 15, top + 3)
    if k < 0.6:
        for i in range(5):
            u = (t / 24 + i / 5) % 1
            size = 0.9 * (1 - u) + 0.2
            c.box(14.6 + a - u * 6 + math.sin(i * 2.4) * 1.5, top - 1 + u * 6, size, size, (GOLD, CREAM)[i % 2])


def snow(c, t):
    for i in range(9):
        c.box((i * 2.1 + math.sin(t / 14 + i) * 0.5) % 17.4, (t * 0.09 + i * 5.3) % 16.5, 0.5, 0.5, "#EAF3FB")


def snowman(c, t, k, top):
    white, shade = "#FFFFFF", "#D5E3F0"
    snow(c, t)
    size = min(1, k / 0.2)                    # 先滚大雪球，再一节节往上放
    w = 2 + 3.6 * size
    c.box(18 - w, GROUND - 3.8 * size, w, 3.8 * size, white)
    c.box(18 - w, GROUND - 0.6, w, 0.6, shade)
    if k > 0.3:
        c.box(13.1, 10.4, 4.4, 2.9, white)
        c.box(13.1, 12.9, 4.4, 0.4, shade)
        for y in (11.1, 12.2):
            c.box(15.1, y, 0.5, 0.5, DARK)
    if k > 0.45:
        c.box(13.7, 7.8, 3.2, 2.7, white)
    if k > 0.55:
        c.box(14.3, 8.6, 0.5, 0.6, DARK)
        c.box(15.9, 8.6, 0.5, 0.6, DARK)
        c.box(13, 9.3, 2.2, 0.5, "#F08A3C")
        c.box(13.3, 10.2, 4, 0.7, RED)
        c.box(16.3, 10.7, 0.8, 1.6, RED)
    if k > 0.65:
        c.box(13.2, 7.4, 4.2, 0.5, DARK)
        c.box(14, 5.6, 2.6, 1.9, DARK)
    busy = k < 0.65
    hand(c, 0, top + 3 if busy else top - 1.4 + beat(t, 5) * 1.6)
    hand(c, 11.4, (top + 6 - min(k, 0.5) * 4 if busy else top + 4) + (beat(t, 5) * 0.9 if busy else 0))


DUCK = [(7.6, 0, 2.8, 2.4, GOLD), (8.2, 0.7, 0.5, 0.6, DARK), (6.6, 1.1, 1.1, 0.7, "#F08A3C"), (7, 2.3, 4.2, 2.4, GOLD),
        (9, 2.9, 1.8, 0.9, "#E0A800")]


def gift(c, t, k, top):
    y = top + 5.4
    opened = k > 0.4
    shake = math.sin(t * 1.3) * 0.4 if k < 0.35 and t // 15 % 2 else 0
    if opened:
        rise(c, y, min(1, (k - 0.4) / 0.12) * 4.6 + beat(t, 8) * 0.3, DUCK)
        for i in range(8):                    # 彩带往外喷
            u = min(1, (k - 0.4) / 0.35)
            if u < 1:
                x = 9 + math.cos(i * 0.9 + 0.2) * 9 * u
                c.box(min(17, max(0, x)), y - 11 * u * (1 - u * 0.7) - i % 3, 0.8, 0.8, CONFETTI[i % 4])
    c.box(5 + shake, y, 8, GROUND - y, GREEN)
    c.box(8.4 + shake, y, 1.2, GROUND - y, RED)
    if not opened:
        c.box(4.6 + shake, y - 0.8, 8.8, 1.2, "#4E9A74")
        c.box(8.4 + shake, y - 0.8, 1.2, 1.2, RED)
        c.box(7 + shake, y - 1.7, 1.6, 0.9, RED)
        c.box(9.4 + shake, y - 1.7, 1.6, 0.9, RED)
    else:                                     # 盖子掉在一边
        c.box(13.4, GROUND - 1.2, 4.4, 1.2, "#4E9A74")
        c.box(15, GROUND - 1.2, 1.2, 1.2, RED)
    if opened:
        hand(c, 1, top - 1.3 + beat(t, 5) * 1.6)
        hand(c, 15, top + 0.3 - beat(t, 5) * 1.6)
    else:
        hand(c, 3.6 + shake, y + 0.6)
        hand(c, 12.4 + shake, y + 0.6)


def firework(c, t, k, top):
    hand(c, 1, top + 3)
    n, u = t // 48, t % 48 / 48
    cx, cy = (4, 13.5, 9)[n % 3], 3.6
    colors = ((PINK, GOLD), (BLUE, CREAM), (GREEN, GOLD))[n % 3]
    if u < 0.3:                               # 从钳子里的花筒窜上去
        v = u / 0.3
        x, y = 16 + (cx - 16) * v, top + 1 + (cy - top - 1) * v
        c.box(x, y, 0.8, 1, GOLD)
        c.box(x + 0.2, y + 1, 0.4, 0.9, "#E8642C")
    else:
        v = (u - 0.3) / 0.7
        size = 0.9 * (1 - v) + 0.15
        for i in range(12):
            a, r = i * math.tau / 12, (3.8 if i % 2 else 2.4) * (1 - (1 - v) ** 3)
            c.box(cx + math.cos(a) * r - size / 2, cy + math.sin(a) * r * 0.85 + v * v - size / 2, size, size, colors[i % 2])
    c.box(15.4, top + 1, 1.2, 3, RED)
    c.box(15.4, top + 1.8, 1.2, 0.5, GOLD)
    hand(c, 15, top + 3)


# ---------- 小动作 ----------
def yawn(c, t, k, top):
    size = math.sin(math.pi * min(1, k * 1.3))
    if size > 0.1:
        c.box(9 - size, top + 4.2, size * 2, size * 2, "#5A2A20")
        c.box(9 - size * 0.6, top + 4.2 + size * 1.3, size * 1.2, size * 0.7, PINK)
    hand(c, 1, top + 3)
    hand(c, 15 - size * 4, top + 3 + size * 1.6)


def snap(c, t, k, top):
    """举起钳子咔咔夹两下。"""
    shut = beat(t, 6) > 0.6
    open_ = 1 - beat(t, 6)
    for x in (0.4, 14.6):
        c.box(x, top + 0.6, 3, 1.4, BODY)
        c.box(x, top - 0.4 - open_ * 0.9, 1.2, 1.8, BODY)
        c.box(x + 1.8, top - 0.4 - open_ * 0.9, 1.2, 1.8, BODY)
        if shut:
            c.box(x + 1, top - 0.4, 1, 1, BODY)
            c.box(x + 1.2, top - 2, 0.5, 0.8, GOLD)


FRONT = {f.__name__: f for f in (rope, hula, skate, sled, car, cloud, meditate, breakdance, luau, drums, game, paint, fish, magic, snowman, gift, firework, yawn, snap)}
BACK = {"rope": lambda c, t, k, top: rope_line(c, t, top, False),
        "hula": lambda c, t, k, top: c.line(hula_ring(t, False), PINK, 0.7)}
SOLO = {"ice": clawd_skate.skate}           # 整只螃蟹都自己画的动作
# 身体偏移 (右, 下, 顺时针转几个 90 度)
POSE = {
    "flip": flip_pose,
    "rope": lambda c, t, k: (0, -2.4 * max(0, math.cos(t * math.tau / 24)), 0),
    "hula": lambda c, t, k: (math.sin(t / 5) * 0.8, 0, 0),
    "skate": lambda c, t, k: (0, -1.3 - ollie(t), 0),
    "snowman": lambda c, t, k: (-1, 0, 0),
    "sled": lambda c, t, k: (0, -1.9 - sled_bump(t), 0),
    "car": lambda c, t, k: (0, -1 + beat(t, 3) * 0.2, 0),
    "cloud": lambda c, t, k: (0, -1.7 + math.sin(t / 14) * 0.5, 0),
    "meditate": lambda c, t, k: (0, lift_off(k) * (-2.2 + math.sin(t / 16) * 0.6), 0),
    "breakdance": breakdance_pose,
    "luau": lambda c, t, k: (math.sin(t / 5) * 0.9, 0, 0),
}
# 用主程序的钳子，这里给出左右两只的高度；不在这里的动作自己画钳子
HANDS = {
    "flip": lambda c, t, k, top: (top, top) if flip_pose(c, t, k)[1] else (top + 3, top + 3),
    "skate": lambda c, t, k, top: (top + 0.6 + beat(t, 11) * 2, top + 2.6 - beat(t, 11) * 2),
    "hula": lambda c, t, k, top: (top + 1, top + 1),
    "look": lambda c, t, k, top: (top + 3, top + 3),
    "sled": lambda c, t, k, top: (top - 1.4 + beat(t, 4) * 1.2,) * 2,
    "cloud": lambda c, t, k, top: (top + 3, top - 1.2 + beat(t, 6) * 2.4 if t % 120 < 40 else top + 3),
    "breakdance": lambda c, t, k, top: (top + beat(t, 12) * 4, top + 4 - beat(t, 12) * 4) if k < 0.3 else (top + 1, top + 1),
    "luau": lambda c, t, k, top: (top + 1 + math.sin(t / 5) * 1.5, top + 1 + math.sin(t / 5 + 0.8) * 1.5),
}
MOVE = {"walk": 0.22, "skate": 0.5, "ice": clawd_skate.speed, "sled": 0.5, "car": 0.7}      # 会移动的动作，每帧走多少格；也可以是按进度算的函数
# 眼神：(样子, 右, 下)，样子是 open / shut / happy / none
LOOK = {
    "sled": lambda t, k: ("happy", 0, 0),
    "cloud": lambda t, k: ("happy" if t % 120 < 40 else "open", 0, 0.4),
    "meditate": lambda t, k: ("shut", 0, 0),
    "breakdance": lambda t, k: ("happy", 0, 0) if k > 0.68 else ("open", 0, 0),
    "luau": lambda t, k: ("shut" if t // 50 % 2 else "happy", 0, 0),
    "flip": lambda t, k: ("open", 0, 0) if 0.08 < k * 2 % 1 < 0.8 else ("happy", 0, 0),
    "rope": lambda t, k: ("open", 0, 0.3),
    "hula": lambda t, k: ("happy", 0, 0),
    "drums": lambda t, k: ("shut" if t // 40 % 3 == 2 else "open", 0, 0.3),
    "game": lambda t, k: ("open", math.sin(t / 8) * 0.4, 0.7),
    "paint": lambda t, k: ("open", 0.6, 0.6) if k < 0.8 else ("happy", 0, 0),
    "fish": lambda t, k: ("open", 0.7, 0.6) if k < 0.72 else ("happy", 0, 0),
    "magic": lambda t, k: ("open", 0, 0.5) if k < 0.6 else ("happy", 0, 0),
    "snowman": lambda t, k: ("open", 0.7, 0.3) if k < 0.7 else ("happy", 0, 0),
    "gift": lambda t, k: ("open", 0, 0.6) if k < 0.45 else ("happy", 0, 0),
    "firework": lambda t, k: ("open", math.sin(t / 48) * 0.4, -0.8),
    "look": lambda t, k: ("open", (-1, 1, -1, 0)[min(3, int(k * 4))], 0),
    "yawn": lambda t, k: ("shut", 0, 0),
    "snap": lambda t, k: ("happy", 0, 0),
}


# ---------- AI 状态的其他画法（第一种在主程序里） ----------
def hammer(c, t, top):
    """叮叮当当敲铁砧。"""
    u = t % 16
    c.box(4.5, GROUND - 3.4, 8, 1.2, "#6B7280")
    c.box(6.5, GROUND - 2.2, 4, 1.2, "#4A4F57")
    c.box(5.5, GROUND - 1, 6, 1, "#4A4F57")
    c.box(6.6, GROUND - 4.2, 3.4, 0.8, "#F08A3C")
    hand(c, 3, GROUND - 5)
    up = ease((u - 4) / 8) * (1 - ease((u - 13) / 3) ** 2)     # 慢慢举，猛地砸
    a = math.pi - up * math.pi * 0.62                         # 锤柄的角度，平着往左是砸到
    hx, hy = 15, GROUND - 5 - up * 2.4
    tx, ty = hx + math.cos(a) * 5.6, hy - math.sin(a) * 5.6
    c.line([(hx, hy), (tx, ty)], WOOD, 0.6)
    c.box(tx - 1.2, ty - 1, 2.4, 2, "#9AA1AC")
    c.box(hx - 1, hy - 1, 2, 2, BODY)
    if u < 6:                                 # 火星
        for i in range(5):
            v = u / 6
            size = 0.6 * (1 - v) + 0.1
            c.box(8.6 + (i - 2) * 2.2 * v, GROUND - 4.6 - math.sin(math.pi * v) * (2 + i % 2 * 1.4), size, size, GOLD)


def write(c, t, top):
    """趴在纸上写字，写满换一张。"""
    y, n = GROUND - 4.4, t // 3 % 48
    c.box(4, y, 10, 4.4, CREAM)
    for row in range(4):
        w = min(12, max(0, n - row * 12)) * 0.7
        if w:
            c.box(4.6, y + 0.6 + row, w, 0.35, "#5A6472")
    x, py = 4.6 + n % 12 * 0.7, y + 0.6 + n // 12
    c.line([(x, py + 0.2), (x + 1.6, py - 0.6)], BLUE, 0.5)
    hand(c, x + 1.2, py - 1)
    hand(c, 2.4, y + 1.4)


def hourglass(c, t):
    """思考泡泡里转着的沙漏。"""
    c.box(12, 5.6, 1, 1, CREAM)
    c.box(8, 0, 9, 5, CREAM)
    u = t % 60 / 60
    c.box(10.8, 0.4, 3.4, 0.5, WOOD)
    c.box(10.8, 4.1, 3.4, 0.5, WOOD)
    c.box(11.2, 0.9, 2.6, 1.3, "#D5E3F0")
    c.box(12, 2.2, 1, 0.6, "#D5E3F0")
    c.box(11.2, 2.8, 2.6, 1.3, "#D5E3F0")
    c.box(11.2, 0.9 + 1.3 * u, 2.6, 1.3 * (1 - u), BODY)
    c.box(12.3, 2.2, 0.4, 1.9, BODY)
    c.box(11.2, 4.1 - 1.3 * u, 2.6, 1.3 * u, BODY)


def bulb(c, t):
    """思考泡泡里的灯泡，忽然亮一下。"""
    c.box(12, 5.6, 1, 1, CREAM)
    c.box(8, 0, 9, 5, CREAM)
    on = t % 50 > 22
    c.box(11.2, 0.8, 2.6, 2, GOLD if on else "#C9CED6")
    c.box(11.7, 2.8, 1.6, 0.5, GOLD if on else "#C9CED6")
    c.box(11.7, 3.4, 1.6, 0.9, "#6B7280")
    if on:
        for x, y in ((9.4, 1.6), (14.7, 1.6), (9.9, 0.4), (14.2, 0.4)):
            c.box(x, y, 0.9, 0.4, GOLD)


def trophy(c, t, top):
    """举起奖杯，一闪一闪。"""
    y = top - 5 + beat(t, 4) * 1.1
    c.box(14, y, 3.4, 2.4, GOLD)
    c.box(13.2, y + 0.4, 0.8, 1.2, "#E0A800")
    c.box(17.2, y + 0.4, 0.8, 1.2, "#E0A800")
    c.box(15.2, y + 2.4, 1, 1.2, "#E0A800")
    c.box(14.3, y + 3.6, 2.8, 0.8, WOOD)
    c.box(14.6, y + 0.4, 0.5, 1.2, CREAM)
    for i in range(3):
        if (t // 6 + i) % 3 == 0:
            x, sy = ((11.6, 1), (12, 5), (1.4, 3))[i]
            c.box(x, sy + 0.5, 1.5, 0.5, GOLD)
            c.box(x + 0.5, sy, 0.5, 1.5, GOLD)
