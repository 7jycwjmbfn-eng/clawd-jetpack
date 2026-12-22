"""花样滑冰：一只能转身的 Clawd，加一套编排好的节目。

别的表演只有正面。这里按身体朝向 yaw 来画：0 朝我们，90 度侧身，180 度背对我们。
腿和钳子的位置都按"身体自己的左右、前后"写，再按朝向投到画面上，所以转起来时手脚会跟着转。
"""
import math

BODY, SHADE, SHELL = "#D97757", "#BF6348", "#C96B4C"
CREAM, STEEL, EYE, GOLD, RED, GREEN = "#FFF8F0", "#8A95A3", "#1A1A1A", "#F2C14E", "#D63B4B", "#5FB58A"
GROUND = 17
LENGTH = 560                                  # 整套节目多少帧
# 四条腿在身体上的位置 (左右, 前后)。前后错开，侧身时才看得出是四条
HIPS = ((-4.5, 1.8), (-2.5, -1.8), (2.5, 1.8), (4.5, -1.8))
sin, cos, pi = math.sin, math.cos, math.pi


def ease(u):
    u = min(1, max(0, u))
    return u * u * (3 - 2 * u)


# ---------- 编排 ----------
# 每一段返回：腿长, 离地, 朝向, 前倾, 四条腿 (左右, 前后, 抬高), 两只钳子 (往外伸, 往前伸, 离头顶多低)
def glide(f, u):
    """压步滑行，腿交替往外荡，钳子像波浪。"""
    legs = []
    for i in range(4):
        a = f / 9 + (0 if i % 2 else pi)
        legs.append((sin(a) * (1.4 if i > 1 else -1.4), cos(a) * 1.8, max(0, sin(a)) * 1.7))
    w = f / 11
    return 3.2 + sin(f / 9 * 2) * 0.25, 0, pi / 4 + sin(f / 22) * 0.75, 0.08, legs, ((2, 0, 2.6 + sin(w) * 2), (2, 0, 2.6 - sin(w) * 2))


def spiral(f, u):
    """燕式滑行：侧身前倾，后腿高高抬起。"""
    up = ease(u * 2.5)
    float_ = sin(f / 12) * 0.35
    legs = ((0, 0, 0), (0, -4.6 * up, (4.4 + float_) * up), (0, -0.6, 0), (0, -5.4 * up, (3 + float_) * up))
    return 3.4, 0, pi / 2, 0.26 * up, legs, ((-3, 5.8, 5 + float_), (-3, -5.2, 2 - float_))


def backward(f, u):
    """转过身，背对我们倒滑，四条腿依次画弧。"""
    legs = []
    for i in range(4):
        a = f / 8 + i * pi / 2
        legs.append((sin(a) * 1.5, cos(a) * 1.2, max(0, cos(a)) * 1.6))
    return 3.2, 0, pi + sin(f / 14) * 0.35, 0, legs, ((2.4, 0, 1.6 + sin(f / 10) * 1.6), (2.4, 0, 1.6 - sin(f / 10) * 1.6))


def crouch(f, u):
    """屈膝蓄力，钳子往后摆。"""
    legs = ((0, 0, 0), (0, -3 * u, 0.8 * u), (0, 0, 0), (0, -3.6 * u, 1.2 * u))
    return 3.2 - 1.5 * ease(u), 0, pi, 0, legs, ((1.6, -2, 5), (1.6, -2, 5))


def jump(f, u):
    """空中转两圈，手脚收紧。"""
    tuck = sin(pi * u)
    legs = tuple((-x * 0.45 * tuck, 0, 0.5 * tuck * (i % 2)) for i, (x, _) in enumerate(HIPS))
    return 2.6, 3.6 * sin(pi * u), pi + ease(u) * 4 * pi, 0, legs, ((-1.5 * tuck, 3 * tuck, 5.2),) * 2


def landing(f, u):
    """单脚落冰，另一侧腿往后划开。"""
    sink = sin(pi * min(1, u * 1.6)) * 1.1
    legs = ((0, 0, 0), (-3 * u, -1, 2.4 * u), (0, 0, 0), (3.4 * u, -1, 1.6 * u))
    return 3.2 - sink, 0, 5 * pi, 0, legs, ((2.8, 0, 1.6), (2.8, 0, 1.6))


def turning(f):
    """三段旋转共用的朝向：先慢，中间飞快，最后慢下来停在正面。"""
    return 5 * pi + 15 * pi * ease((f - SPIN) / (FINALE - SPIN))


def camel(f, u):
    """燕式旋转：一条腿平伸出去跟着转。"""
    legs = ((0.6, 0, 0), (1.5, -5 * u, 3.4 * u), (-0.6, 0, 0), (-1, -5.4 * u, 2.4 * u))
    return 3.4, 0, turning(f), 0.16, legs, ((2.6, 0, 1.8), (2.6, 0, 1.8))


def sit(f, u):
    """蹲踞旋转：身子压低，一条腿往前伸直。"""
    legs = ((1, 0, 0), (1, 0, 0), (-1, 4.8, 0.9), (-2, 0, 0))
    return 1.5, 0, turning(f), 0.08, legs, ((-1, 4.4, 5.4), (-1, 4.4, 5.4))


def upright(f, u):
    """直立旋转：腿并拢交叉，两只钳子举过头顶。"""
    legs = ((2.6, 0.6, 0), (1.6, 0, 0), (-1.4, 1.4, 1.5), (-2.8, 0, 0))
    return 3.8, 0, turning(f), 0, legs, ((-2.2, 0, -2.2), (-2.2, 0, -2.2))


def finale(f, u):
    """定格亮相，再鞠躬谢幕。"""
    bow = sin(pi * min(1, max(0, (u - 0.5) / 0.35)))
    legs = ((0, 0, 0), (0, 0, 0), (0.4, 0, 0), (2.4, 0.6, 0.5 * (1 - bow)))
    return 3.3 - bow * 1.7, 0, 20 * pi, 0, legs, ((2.4 - bow * 3, 3 * bow, 3.4 + bow), (1.4 + bow, 0, -1.6 + bow * 5 + sin(f / 6) * 0.4))


# (开始的帧, 动作, 每帧往前滑多少格)
PROGRAM = ((0, glide, 0.36), (110, spiral, 0.55), (185, backward, 0.42), (245, crouch, 0.42), (260, jump, 0.6),
           (296, landing, 0.36), (328, camel, 0.03), (368, sit, 0), (408, upright, 0), (468, finale, 0))
SPIN, FINALE = 328, 468


def part(f):
    return max(i for i, p in enumerate(PROGRAM) if f >= p[0])


def flat(pose):
    n, lift, yaw, lean, legs, arms = pose
    return [n, lift, yaw, lean, *(v for q in (*legs, *arms) for v in q)]


def pose_at(f):
    """当前姿势；每段开头的几帧和上一段混合，免得突然跳变。"""
    i = part(f)
    start, move, _ = PROGRAM[i]
    end = PROGRAM[i + 1][0] if i + 1 < len(PROGRAM) else LENGTH
    now = flat(move(f, (f - start) / (end - start)))
    soft = 5 if move in (jump, landing) else 14
    if i and f - start < soft:
        w = ease((f - start) / soft)
        old = flat(PROGRAM[i - 1][1](f, 1))
        lift = now[1]
        now = [a + (b - a) * w for a, b in zip(old, now)]
        now[1] = lift
    return now


def speed(k):
    return PROGRAM[part(k * LENGTH)][2]


# ---------- 会转身的 Clawd ----------
def limb(c, x0, y0, x1, y1, wide, color):
    """用方块一格格接出来的胳膊或腿。"""
    n = max(2, math.ceil(max(abs(x1 - x0), abs(y1 - y0)) / 0.8))
    for i in range(n + 1):
        x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
        c.box(x - wide / 2, y - wide / 2, wide, wide, color)


def figure(c, f, mood):
    n, lift, yaw, lean, *rest = pose_at(f)
    legs = [rest[i * 3:i * 3 + 3] for i in range(4)]
    arms = [rest[12 + i * 3:15 + i * 3] for i in range(2)]
    a = round(yaw * c.dir / (pi / 4)) * pi / 4                # 分八个朝向，保持像素感
    C, S = cos(a), sin(a)
    C, S = (0 if abs(C) < 0.01 else C), (0 if abs(S) < 0.01 else S)
    wide = 7 + 5 * abs(C)
    floor = GROUND - 0.4 - lift
    bottom = floor - n
    top = bottom - 7
    lean *= S

    def spot(x, z):
        return 9 + x * C + z * S, -x * S + z * C              # 画面上的横坐标，离我们多近

    def tilt(y):
        return round(lean * (bottom - y) * 4) / 4

    def leg(i):
        (hx, hz), (ox, oz, up) = HIPS[i], legs[i]
        x0, near = spot(hx, hz)
        x1, _ = spot(hx + ox, hz + oz)
        x0 = min(max(x0, 9 - wide / 2 + 0.5), 9 + wide / 2 - 0.5)
        x1, y1 = min(max(x1, 1), 17), floor - 1.2 - up
        limb(c, x0, bottom - 0.4, x1, y1, 1, BODY if near >= 0 else SHADE)
        c.box(x1 - 0.8, y1 + 0.2, 1.7, 0.7, CREAM)            # 冰鞋、冰刀
        c.box(x1 - 1, y1 + 0.95, 2.1, 0.25, STEEL)

    def arm(i):
        out, front, low = arms[i]
        side = (-1, 1)[i]
        x0, _ = spot(side * 5, 0)
        x1, _ = spot(side * (6 + out), front)
        x0 = min(max(x0, 9 - wide / 2 + 0.6), 9 + wide / 2 - 0.6) + tilt(top + 4.6)
        x1, y1 = min(max(x1 + tilt(top + low), 1), 17), max(1, top + low)
        near = arm_near(i) >= 0
        limb(c, x0, top + 4.6, x1, y1, 1.2, BODY if near else SHADE)
        c.box(x1 - 1, y1 - 1, 2, 2, BODY if near else SHADE)

    def arm_near(i):
        return spot((-1, 1)[i] * (6 + arms[i][0]), arms[i][1])[1]

    order = sorted(range(4), key=lambda i: spot(*HIPS[i])[1])
    for i in order:
        leg(i)
    behind = [i for i in (0, 1) if arm_near(i) < -0.5]
    for i in behind:
        arm(i)

    cape = c.outfit["extra"].get() == "披风"
    flow = -S * 1.2 + sin(f / 4) * 0.4
    if cape and C >= 0:
        c.box(9 - wide / 2 - 1 + flow, top + 1.5, wide + 2, bottom - top, "#8E1F2F")

    for row in range(7):                                      # 身体一行行画，才能前倾
        c.box(9 - wide / 2 + tilt(top + row + 0.5), top + row, wide, 1, BODY)
    if C < 0:                                                 # 背面：背壳、两道壳纹和小尾巴
        w = wide - 3
        x = 9 - w / 2
        c.box(x, top + 1, w, 4.6, SHELL)
        c.box(x + 0.8, top + 0.6, w - 1.6, 0.4, SHELL)
        c.box(x + 0.8, top + 5.6, w - 1.6, 0.4, SHELL)
        for y, trim in ((2.3, 0.6), (4, 1.2)):
            c.box(x + trim, top + y, w - trim * 2, 0.35, SHADE)
        c.box(8.75, top + 1.2, 0.5, 4.2, SHADE)
        c.box(8.4, bottom - 0.8, 1.2, 0.8, SHADE)
    elif C == 0:                                              # 侧面：背后露出一条壳边
        for row in range(1, 6):
            c.box(9 - S * 3.1 - 0.4 + tilt(top + row + 0.5), top + row, 0.8, 1, SHELL)

    if C >= 0:
        for ex in (-3.5, 3.5) if C else (0,):
            x = 9 + ex * C + S * 2.1 + tilt(top + 3)
            if mood == "happy":
                for i, j in ((0, 1), (1, 0), (2, 1)):
                    c.box(x - 1.05 + i * 0.7, top + 2 + j * 0.7, 0.7, 0.7, EYE)
            elif mood == "shut" or f % 110 < 5:
                c.box(x - 1, top + 3, 2, 0.5, EYE)
            else:
                c.box(x - 0.5, top + 2, 1, 2, EYE)

    def wear(parts, back_ok):
        big = []
        for x, y, w, h, color in parts:
            if C < 0:                                         # 前面的小装饰背面看不见
                inside = any(X <= x and x + w <= X + W and Y <= y + 0.11 and y + h <= Y + H + 0.41 for X, Y, W, H in big)
                if not back_ok(w) or w <= 2.2 and inside:
                    continue
            big.append((x, y, w, h))
            r = wide / 12
            mid = (x + w / 2 - 9) * r * (-1 if C < 0 else 1) + (S * 1.4 * (w < 5 and y > 0) if C >= 0 else 0)
            drift = flow * 0.6 if y >= 6 else 0               # 围巾尾巴飘起来
            c.box(9 + mid - w * r / 2 + tilt(top + y) + drift, top + y, w * r, h, color)

    extra, glasses = c.worn("extra"), c.worn("glasses")
    wear(extra, lambda w: w >= 12)
    if cape and C < 0:
        c.box(9 - wide / 2 - 0.5, top + 0.8, wide + 1, 3, "#A82836")
        c.box(9 - wide / 2 - 1 + flow, top + 3.8, wide + 2, bottom - top - 3, "#A82836")
    wear(glasses, lambda w: w >= 11)
    wear(c.worn("hat"), lambda w: True)
    for i in (0, 1):
        if i not in behind:
            arm(i)
    return a


def skate(c, t, k, top):
    f = min(LENGTH - 1, k * LENGTH)
    i = part(f)
    start, move, v = PROGRAM[i]
    age = f - start
    c.box(0, GROUND - 0.4, 18, 0.4, "#BFE3F5")                # 冰面和划痕
    for j in range(3):
        c.box((j * 7 - f * v * c.dir) % 17, GROUND - 0.3, 1.6, 0.15, "#FFFFFF")
    mood = {"spiral": "happy", "finale": "happy", "landing": "happy", "upright": "shut"}.get(move.__name__, "open")
    spin = move in (camel, sit, upright)
    if spin:                                                  # 身后的旋风线
        a = pose_at(f)[2] * c.dir
        low, r = (13.5, 8.3) if move is sit else (11, 7.6)
        for j in range(3):
            b = a + j * math.tau / 3
            c.line([(9 + cos(b + q / 6) * r, low + j - 1 + sin(b + q / 6) * 1.6) for q in range(6)], "#D6ECFA", 0.25)
    figure(c, f, mood)
    if move is landing and age < 16 or move is jump and age < 10:       # 起跳、落冰溅起冰花
        for j in range(8):
            u = age / 16
            x = 9 + (j - 3.5) * 2.2 * (0.4 + u)
            c.box(x, GROUND - 0.8 - sin(pi * u) * (1.2 + j % 3), 0.55, 0.55, "#FFFFFF")
    elif v > 0.1 and move is not jump:                        # 冰刀后面的细冰屑
        for j in range(3):
            u = (f / 12 + j / 3) % 1
            x = 9 - c.dir * (5.5 + u * 3)
            c.box(x, GROUND - 0.7 - sin(u * pi) * 0.9, 0.4, 0.4, "#FFFFFF")
    if move is upright:                                       # 越转越亮的星星
        for j in range(6):
            u = (f / 26 + j / 6) % 1
            b = j * 2.4 + f / 9
            s = 0.8 * (1 - u) + 0.15
            c.box(9 + cos(b) * (4 + u * 4.5) - s / 2, 9 - u * 8 + j % 3, s, s, (GOLD, CREAM)[j % 2])
    if move is finale:                                        # 观众抛来的花
        for j, x in enumerate((1.4, 15.8, 3.2, 14)):
            y = min(GROUND - 1.6, (age - 14 - j * 9) * 0.55)
            if y > 0:
                c.box(x, y, 1.1, 1, (RED, "#F08CB0")[j % 2])
                c.box(x + 0.3, y + 0.3, 0.4, 0.4, GOLD)
                c.box(x + 0.35, y + 1, 0.4, 0.7, GREEN)
