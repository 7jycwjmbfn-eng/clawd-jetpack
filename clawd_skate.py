"""花样滑冰：一只能转身的 Clawd，加一套编排好的节目。

别的表演只有正面。这里按身体朝向 yaw 来画：0 朝我们，90 度侧身，180 度背对我们。
腿和钳子的位置都按"身体自己的左右、前后"写，再按朝向投到画面上，所以转起来时手脚会跟着转。
"""
import math

BODY, SHADE = "#D97757", "#BE684D"
CREAM, EYE, GOLD, RED, GREEN = "#FFF8F0", "#1A1A1A", "#F2C14E", "#D63B4B", "#5FB58A"
GROUND = 17
LENGTH = 560                                  # 整套节目多少帧
# 四条腿的大致位置 (左右, 前后)，编排里收腿时用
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
    return 2.6, 2.8 * sin(pi * u), pi + ease(u) * 4 * pi, 0, legs, ((-1.5 * tuck, 3 * tuck, 5.2),) * 2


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
# 画在细一档的像素格上：身体 16 点宽、9 点高，一点是 0.75 格。
# 转身不画窄侧影：身体一直是大方块，侧面用一条深色边表示，眼睛跟着平移。
DOT = 0.75
WIDE, TALL = 16, 9
LEGS = (0, 4, 10, 14)                         # 四条腿在身体下的位置，每条 2 点宽
# 朝向 0~4（正面、斜前、侧、斜后、背面）-> (身体宽, 后侧深色边宽, 前侧深色边宽, 两眼位置)
VIEWS = ((16, 0, 0, (2, 12)), (16, 3, 0, (5, 13)), (15, 4, 0, (5, 11)), (16, 0, 4, ()), (16, 0, 0, ()))


def figure(c, f, mood):
    n, lift, yaw, lean, *rest = pose_at(f)
    legs = [rest[i * 3:i * 3 + 3] for i in range(4)]
    arms = [rest[12 + i * 3:15 + i * 3] for i in range(2)]
    turn = round(yaw * c.dir / (pi / 4)) % 8                  # 分八个朝向
    way = 1 if turn <= 4 else -1                              # 脸朝画面右边还是左边
    view = min(turn, 8 - turn)
    a = turn * pi / 4
    C, S = round(cos(a), 2), round(sin(a), 2)
    wide, back_edge, front_edge, eyes = VIEWS[view]
    dots = {}
    c.pose = (0, -lift, 0)                                    # 离地是连续的，不按格子跳

    def put(x, y, w, h, color):
        for j in range(int(y), int(y + h)):
            for i in range(int(x), int(x + w)):
                if 0 <= i < 24:
                    dots[i, j] = color

    def px(v):
        return int(math.floor(v / DOT + 0.5))

    # 竖向以冰面为 0，往上是负数
    beat = 0
    foot = -1
    hip = foot - max(1, px(n * 0.8))
    head = hip - TALL + beat
    back = max(-(ox * C + oz * S) * way for ox, oz, _ in legs)               # 有腿往后伸时，身体往前让两点
    left = 12 - wide // 2 + (way * 2 if back > 3 and lift < 0.1 else 0)
    lean = lean * S * 9

    def slip(y):
        """第 y 行往旁边错开几点，做出倾斜。"""
        return round(lean * (hip - y) / TALL)

    def leg(i):
        ox, oz, up = legs[i]
        slot = LEGS[i] if way * (1 if view < 3 else -1) > 0 else LEGS[::-1][i]
        dx = px(ox * C + oz * S)
        if abs(dx) > 3:                                       # 伸得远的腿从身体边上出去
            slot = 0 if dx < 0 else wide - 2
        x0 = left + min(slot, wide - 2)
        dx = max(-x0, min(22 - x0, dx))
        y1 = foot - 1 - px(up)
        color = SHADE if back_edge and (slot < 3 if way > 0 else slot > 12) else BODY
        steps = max(abs(dx), y1 - hip + 1, 1)
        for q in range(steps + 1):
            u = q / steps
            put(x0 + round(dx * u), round(hip - 1 + (y1 - hip + 1) * u), 2, 1 if abs(dx) < 3 else 2, color)
        put(x0 + dx, y1, 2, 1, CREAM)                         # 白冰鞋和冰刀
        put(x0 + dx + min(way, 0), y1 + 1, 3, 1, "#A9BCCF")

    def arm(i):
        out, front, low = arms[i]
        side = (-1, 1)[i]
        flat_c = C if abs(C) > 0.1 else 0.7
        x = side * (6 + max(-6, out)) * flat_c + front * S
        if abs(front * S) > 3 and side * front * S > 0 or view == 2 and abs(front) > 5:
            x = front * S * 1.35                              # 往前或往后伸直
        y = head + px(low)
        trailing = back_edge and x * way < 0
        color = SHADE if trailing else BODY
        if low < 0:                                           # 举过头顶
            gx = 12 + round(math.copysign(5, x)) - 2 + slip(head)
            put(gx, head - 4, 4, 4, color)
        elif abs(x) < 5:                                      # 收在身前，背面看不见
            if view < 3:
                gx = 12 + px(x) - 2
                put(gx, y - 1, 4, 3, BODY)
                put(gx - 1, y, 1, 3, SHADE)
                put(gx, y + 2, 4, 1, SHADE)
        else:                                                 # 往旁边伸：贴身一截，外面一截随高低错开
            sign = 1 if x > 0 else -1
            mid = head + 4
            edge = (left + wide if sign > 0 else left) + slip(mid)
            reach = 3 + min(2, max(0, px(abs(x) - 6.5)))
            y = max(head - 1, min(mid + 3, y))
            near, far = 2, reach - 1
            joint = round((mid + y) / 2)
            put(edge if sign > 0 else edge - near, joint - 1, near, 3, color)
            put(edge + near - 1 if sign > 0 else edge - near - far + 1, y - 1, far, 3, color)

    # 后面的腿先画
    for i in sorted(range(4), key=lambda i: -legs[i][2]):
        leg(i)
    for i in (0, 1):
        if view > 2:
            arm(i)
    for y in range(head, hip):
        x = left + slip(y)
        put(x, y, wide, 1, BODY)
        put(x if way > 0 else x + wide - back_edge, y, back_edge, 1, SHADE)
        put(x + wide - front_edge if way > 0 else x, y, front_edge, 1, SHADE)
    if view == 4:                                             # 背面：没有脸，露出小尾巴
        put(11, hip - 2, 2, 2, SHADE)
    def face():
        for e in eyes:
            x = left + (e if way > 0 else wide - 2 - e) + slip(head + 3)
            if mood == "happy":
                for i, j in ((-1, 1), (0, 0), (1, 0), (2, 1)):
                    put(x + i, head + 2 + j, 1, 1, EYE)
            elif mood == "shut" or f % 110 < 5:
                put(x - 1 + (way < 0 and e == 13), head + 3, 3, 1, EYE)
            else:
                put(x, head + 2, 2, 2, EYE)

    face()

    def flush():
        """把像素按行拼成长条画出去，然后清空。"""
        for y in sorted({j for _, j in dots}):
            row = sorted(i for i, j in dots if j == y)
            while row:
                i = j = row[0]
                while (j + 1, y) in dots and dots[j + 1, y] == dots[i, y]:
                    j += 1
                c.box(i * DOT, GROUND - 0.3 + y * DOT, (j + 1 - i) * DOT, DOT, dots[i, y])
                row = [q for q in row if q > j]
        dots.clear()

    top = GROUND - 0.3 + head * DOT
    bottom = GROUND - 0.3 + hip * DOT
    span = wide * DOT
    cape = c.outfit["extra"].get() == "披风"
    behind = view > 2
    flow = -S * 1.2 + sin(f / 4) * 0.4
    if cape and not behind:
        c.box(9 - span / 2 - 1 + flow, top + 1.5, span + 2, bottom - top, "#8E1F2F")
    flush()

    def wear(parts, back_ok):
        big = []
        for x, y, w, h, color in parts:
            if behind:                                        # 前面的小装饰背面看不见
                inside = any(X <= x and x + w <= X + W and Y <= y + 0.11 and y + h <= Y + H + 0.41 for X, Y, W, H in big)
                if not back_ok(w) or w <= 2.2 and inside:
                    continue
            big.append((x, y, w, h))
            r = span / 12
            mid = (x + w / 2 - 9) * r * (-1 if behind else 1) + (S * 1.6 if w < 5 and y > 0 and not behind else 0)
            drift = flow * 0.6 if y >= 6 else 0               # 围巾尾巴飘起来
            c.box(9 + mid - w * r / 2 + slip(head + y / DOT) * DOT + drift, top + y, w * r, h, color)

    wear(c.worn("extra"), lambda w: w >= 12)
    if cape and behind:
        c.box(9 - span / 2 - 0.5, top + 0.8, span + 1, 3, "#A82836")
        c.box(9 - span / 2 - 1 + flow, top + 3.8, span + 2, bottom - top - 3, "#A82836")
    wear(c.worn("glasses"), lambda w: w >= 11)
    wear(c.worn("hat"), lambda w: True)
    if not behind:
        for i in (0, 1):
            arm(i)
        if min(q[2] for q in arms) >= 0 and not c.worn("glasses"):
            face()                                            # 钳子挥过脸时，眼睛还在最前面
        flush()
    c.pose = (0, 0, 0)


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
