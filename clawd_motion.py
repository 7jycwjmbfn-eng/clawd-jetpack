"""让 Clawd 动得有弹性。

主程序只说"现在该是什么姿势"，这里用弹簧去追那个姿势，于是起跳会拉长、落地会压扁、
急停会晃一下、帽子慢半拍，两个姿势之间也不会硬切。时间单位是帧，每秒 30 帧，可以是小数。
"""
import math


class Frame(float):
    """带小数的帧数。整除得到整数，所以 t // 5 % 2 这类分格写法照常能用，sin(t / 5) 则变得连续。"""
    def __floordiv__(self, n):
        return int(float.__floordiv__(self, n))

    def __mod__(self, n):
        return Frame(float.__mod__(self, n))


def beat(t, n):
    """在 0 和 1 之间平滑来回，每 n 帧到一头。"""
    return (1 - math.cos(math.pi * t / n)) / 2


def ease(u):
    u = min(1, max(0, u))
    return u * u * (3 - 2 * u)


class Spring:
    def __init__(self, x=0.0, k=0.18, d=0.72):
        self.x, self.v, self.k, self.d = x, 0.0, k, d

    def go(self, to, dt):
        n = max(1, math.ceil(dt * 2))
        for _ in range(n):
            self.v = (self.v + (to - self.x) * self.k * dt / n) * self.d ** (dt / n)
            self.x += self.v * dt / n
        return self.x

    def snap(self, x):
        self.x, self.v = x, 0.0


class Rig:
    """tall 高矮(1 是原样)，lean 头顶往右歪几格，face 转向(-1 左侧身 ~ 1 右侧身)，hat 帽子离头多高，swing 帽尖往右甩几格。"""
    def __init__(self):
        self.tall = Spring(1, 0.2, 0.7)
        self.lean = Spring(0, 0.14, 0.74)
        self.face = Spring(0, 0.16, 0.62)
        self.hat = Spring(0, 0.3, 0.6)
        self.swing = Spring(0, 0.1, 0.8)
        self.arms = Spring(3, 0.3, 0.6), Spring(3, 0.3, 0.6)
        self.eyes = Spring(0, 0.3, 0.5), Spring(0, 0.3, 0.5)
        self.t, self.dt, self.key, self.hands, self.n = None, 0, None, [], 0
        self.base = 17

    def begin(self, t, key):
        """新的一帧。画面不连续（倒退或跳了很多帧）时直接摆到位，不用弹簧追。"""
        self.dt = t - self.t if self.t is not None else -1
        self.cut = not 0 <= self.dt <= 6
        self.t, self.n = t, 0
        if key != self.key:
            self.key, self.hands = key, []

    def follow(self, spring, to):
        if self.cut:
            spring.snap(to)
        return spring.go(to, self.dt) if self.dt > 0 and not self.cut else spring.x

    def kick(self, v):
        """给一下冲击：负数压扁，正数拉长。"""
        self.tall.v += v

    def hand(self, x, y):
        """这一帧里第 n 只钳子，平滑地追过去。"""
        i, self.n = self.n, self.n + 1
        if i >= len(self.hands):
            self.hands.append([x, y])
        q = self.hands[i]
        if self.cut or abs(q[0] - x) + abs(q[1] - y) > 5:
            q[:] = x, y
        else:
            w = 1 - 0.5 ** self.dt
            q[0] += (x - q[0]) * w
            q[1] += (y - q[1]) * w
        return q

    def place(self, x, y):
        """按高矮和歪斜挪动一个点。"""
        tall = min(1.35, max(0.6, self.tall.x))
        up = self.base - y
        return 9 + (x - 9) * (1 + (1 - tall) * 0.6) + self.lean.x * up / 9, 17 - (17 - y) * tall


def drive(c, s, trick, t, k):
    """各个状态想要的 (高矮, 歪斜, 转向)。"""
    sin, wave = math.sin, lambda n: math.sin(math.pi * t / n)
    d = c.dir
    calm = 1 + sin(t / 13) * 0.035
    if s == "sleep":
        return 0.97 + sin(t / 24) * 0.06, 0, 0
    if s == "walk":
        return 1 + abs(wave(10)) * 0.05, d * 0.7, d
    if s == "dance":                          # 左右换重心，一拍一蹲
        return 0.94 + abs(wave(9)) * 0.16, wave(18) * 1.4, max(-1, min(1, wave(36) * 3))
    if s == "wave":
        return 1 + wave(6) * 0.03, -0.9, 0.7
    if s in ("guitar", "drums"):
        return 0.96 + abs(wave(10)) * 0.09, wave(20) * (0.7 if s == "guitar" else 0.4), 0
    if s in ("hula", "luau"):
        return 0.98 + abs(sin(t / 5)) * 0.05, -sin(t / 5) * 1.1, sin(t / 5) * 0.5 if s == "luau" else 0
    if s == "rope":
        return 0.93 + 0.14 * max(0, math.cos(t * math.tau / 24)), 0, 0
    if s == "skate":
        return 0.95 + sin(t / 7) * 0.04, d * 0.6 + sin(t / 11) * 0.6, d
    if s in ("sled", "car"):
        return 1 + sin(t / 3) * 0.02, -d * 0.5, d
    if s == "breakdance":
        return 0.95 + abs(sin(t / 4)) * 0.1, sin(t / 4) * 0.8, 0
    if s == "stretch":                        # 先往下缩，再伸长，左右各歪一下
        return 0.86 if k < 0.15 else 1.14 if k < 0.85 else 0.95, sin((k - 0.15) * math.tau) * 1.8 if 0.15 < k < 0.85 else 0, 0
    if s == "yawn":
        return 1 + sin(math.pi * k) * 0.12, 0, 0
    if s == "look":
        way = (-1, 1, -1, 0)[min(3, int(k * 4))]
        return calm, way * 0.4, way
    if s == "snap":
        return 0.96 + abs(wave(6)) * 0.08, wave(12) * 0.4, 0
    if s == "lift":
        return 0.9 + 0.14 * beat(t, 18), 0, 0
    if s == "dizzy":
        return 1 + math.cos(t / 5) * 0.05, sin(t / 5) * 1.6, sin(t / 5) * 0.6
    if s == "snack":
        return 1 + wave(5) * 0.025, 0, 0
    if s in ("fish", "snowman", "paint"):
        return calm, 0.3, 0.6
    if s == "cloud":
        return calm, sin(t / 20) * 0.5, 0
    if s == "work":
        return 0.985 + abs(wave(4)) * 0.03, 0, 0
    if s == "done":
        return 0.95 + abs(wave(8)) * 0.14, wave(16) * 0.7, 0
    if s == "alert":                          # 催人：抖两下歇一下
        return calm, sin(t * 1.1) * 0.6 if t % 45 < 14 else 0, 0
    if s == "error":
        return 0.93, sin(t * 1.7) * 0.18, 0
    if s in ("think", "juggle"):
        return calm, sin(t / 18) * 0.5, 0.5 if s == "think" else 0
    if trick:
        return calm, 0, 0
    look = c.gaze()[0]                        # 闲着：慢慢呼吸，鼠标在旁边就侧过身去看
    return calm, sin(t / 41) * 0.25 + look * 0.25, max(-1, min(1, look * 1.4)) if abs(look) > 0.45 else 0
