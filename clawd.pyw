"""Clawd Jetpack 桌面宠物。双击运行；左键点它会跳，按住可拖动，右键出菜单。只用标准库。
拖到窗口上松手，它会背火箭跳上窗口顶边；在空中松手就撑伞落下；往上甩一把就发射。

右键「连接 AI 工具」后，它会跟着 Claude Code、Codex、Kimi 等工具的状态做动作。
状态联动、眼睛跟随、闲置睡觉的思路参考了 github.com/rullerzhou-afk/clawd-on-desk，
代码和画面均为自行编写。Clawd 形象属于 Anthropic，本程序是非官方的自用小玩具。
"""
import json
import math
import os
import random
import sys
import time
import tkinter as tk
from tkinter import filedialog

import clawd_agents as agents
import clawd_motion as motion
import clawd_tricks as tricks
from clawd_wardrobe import EXTRAS, FAVORITES, GLASSES, HATS, SAY, SETS, SLOTS, TRICKS

if sys.platform == "darwin":
    from clawd_mac import (FONT, FONT_SIZE, KEY, MENU_CLICKS, MONO, autostart, away_seconds, button_style, fullscreen,
                           list_windows, only_one, prepare, window_rect, work_area)
else:
    from clawd_windows import (FONT, FONT_SIZE, KEY, MENU_CLICKS, MONO, autostart, away_seconds, button_style, fullscreen,
                               list_windows, only_one, prepare, window_rect, work_area)

BODY = "#D97757"
SHADE = "#BE684D"     # 转身时露出的侧面
EYE = "#1A1A1A"
HEART = "#E8456B"
CREAM = "#FFF8F0"
COLS, ROWS = 18, 22  # 画布格数，上方留给降落伞、道具，脚下留给火箭尾焰
GROUND = 17          # 脚底所在行
FPS = 60             # 每秒画多少次
STEP = 30            # 动作和物理每秒走多少步，所有帧数都按它算
SLEEP_AFTER = 60     # 键鼠多少秒没动就睡觉

HOME = agents.HOME
SESSIONS = os.path.join(HOME, "sessions")
CONFIG = os.path.join(HOME, "config.json")

def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


# ---------- AI 工具的状态 ----------
def read_agents():
    """汇总所有会话，返回 (当前状态, 需要播报的会话列表)。"""
    now, states, news, subs = time.time(), [], [], 0
    try:
        files = os.listdir(SESSIONS)
    except OSError:
        return None, []
    for f in files:
        path = os.path.join(SESSIONS, f)
        try:
            age = now - os.path.getmtime(path)
            if age > 86400:
                os.remove(path)
            elif f.endswith(".sub"):
                subs += age < 1800
            elif f.endswith(".json"):
                d = read_json(path)
                s, age = d["state"], now - d["ts"]
                if s in ("done", "alert", "fail") and age < 5:
                    news.append((f, d["ts"], s, d.get("tool", ""), d.get("name", "")))
                # 过期处理：报错和批准之后没有专门的事件，按时间回到干活
                if s == "error" and age > 4 or s == "alert" and age > 60:
                    s = "work"
                limit = {"done": 5, "fail": 5, "idle": 0, "think": 600, "sweep": 120}.get(s, 1800)
                if age < limit:
                    states.append("error" if s == "fail" else s)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    for s in ("alert", "error", "done", "sweep"):
        if s in states:
            return s, news
    if states and (subs or states.count("work") > 1):
        return "juggle", news
    return next((s for s in ("work", "think") if s in states), None), news


class Clawd:
    def __init__(self):
        self.root = root = tk.Tk()
        root.title("Clawd")
        prepare(root)
        self.cv = tk.Canvas(root, bg=KEY, highlightthickness=0, cursor="hand2")
        self.cv.pack()

        try:
            cfg = read_json(CONFIG)
        except (OSError, ValueError):
            cfg = {}
        self.px = cfg.get("size") if cfg.get("size") in (4, 7, 11) else 7
        self.state, self.left = "idle", 60   # 自己的动作和剩余帧数
        self.agent = None                    # AI 工具的状态，优先于自己的动作
        self.style = 0                       # 同一个 AI 状态有几种画法，每次换状态抽一种
        self.pose = (0, 0, 0)                # 画身体时的偏移和翻转
        self.told = set()
        self.napping = False                 # 因为没人动键鼠而睡着
        self.t = 0
        self.frac = 0.0      # 离下一步还差多少，画面用它补出两步之间的样子
        self.clock, self.last = 0.0, time.perf_counter()
        self.wind = 0        # 起跳前下蹲还剩几步
        self.power = 0
        self.rig = motion.Rig()
        self.soft = False    # 正在画的东西要不要跟着身体压扁、歪斜
        self.dir = 1
        self.vy = 0.0
        self.mode = None     # None 站着 / air 小跳或下坠 / jet 火箭 / chute 降落伞
        self.mt = 0          # 当前 mode 已过的帧数
        self.perch = None    # 站着的窗口 (句柄, 边框)，None 表示站在任务栏上
        self.goal = None     # 火箭目标 (句柄, 落点中心离窗口左边多远)
        self.apex = 0        # 没有目标窗口时飞到多高
        self.skip = None     # 跳伞时要略过的窗口
        self.lost = 0
        self.clicks = []     # 最近几次点击的时间，连点会晕
        self.next_chat = time.time() + random.uniform(60, 180)
        self.quiet = tk.BooleanVar(value=bool(cfg.get("quiet")))
        worn = cfg.get("outfit") if isinstance(cfg.get("outfit"), dict) else {}
        self.outfit = {key: tk.StringVar(value=worn.get(key) if worn.get(key) in items else "")
                       for _, key, items in SLOTS}
        self.trail = []      # 拖动轨迹，用来判断是不是往上甩
        self.love = 0
        self.grab = None
        self.moved = False
        self.lazy = tk.BooleanVar(value=bool(cfg.get("lazy")))
        self.size = tk.IntVar(value=self.px)
        self.links = {code: tk.BooleanVar() for code in agents.TOOLS}
        agents.refresh_hook()
        self.seen = cfg.get("seen") if isinstance(cfg.get("seen"), list) else None   # 已经问过要不要接的工具
        self.panel = None
        self.hidden = False
        self.boot = tk.BooleanVar()
        self.bubble = None
        self.bubble_job = None

        l, _, r, b = work_area()
        self.resize()
        x = cfg.get("x")
        self.x = float(x if isinstance(x, (int, float)) else random.randint(l, max(l, r - self.w)))
        self.y = float(b - self.foot)
        self.was = self.x, self.y
        self.spot = None
        self.vel = 0, 0

        self.cv.bind("<ButtonPress-1>", self.press)
        self.cv.bind("<B1-Motion>", self.drag)
        self.cv.bind("<ButtonRelease-1>", self.release)
        for click in MENU_CLICKS:
            self.cv.bind(click, self.popup)

        m = self.menu = tk.Menu(root, tearoff=0)
        dress = tk.Menu(m, tearoff=0)
        sets = tk.Menu(dress, tearoff=0)
        for name, parts in SETS.items():
            sets.add_command(label=name, command=lambda parts=parts: self.wear(*parts))
        dress.add_cascade(label="套装", menu=sets)
        for title, key, items in SLOTS:
            sub = tk.Menu(dress, tearoff=0)
            for name in ("", *items):
                sub.add_radiobutton(label=name or "不戴", value=name, variable=self.outfit[key], command=self.dressed)
            dress.add_cascade(label=title, menu=sub)
        dress.add_separator()
        dress.add_command(label="随机搭配", command=self.wear_random)
        dress.add_command(label="全脱掉", command=lambda: self.wear("", "", ""))
        m.add_cascade(label="换装", menu=dress)
        show = tk.Menu(m, tearoff=0)
        show.add_command(label="挥挥手", command=lambda: self.act("wave", 75))
        for i, (code, (name, _)) in enumerate(TRICKS.items(), 1):
            show.add_command(label=name, columnbreak=i % 10 == 0, command=lambda code=code: self.perform(code, True))
        m.add_cascade(label="表演", menu=show)
        m.add_command(label="睡觉", command=lambda: self.act("sleep", 900))
        m.add_command(label="背火箭飞上去", command=self.fly_up)
        m.add_command(label="跳伞下来", command=self.bail)
        m.add_checkbutton(label="待在原地", variable=self.lazy, command=self.stay)
        m.add_checkbutton(label="安静点（不主动说话）", variable=self.quiet, command=self.save)
        sizes = tk.Menu(m, tearoff=0)
        for name, v in (("小", 4), ("中", 7), ("大", 11)):
            sizes.add_radiobutton(label=name, value=v, variable=self.size, command=self.set_size)
        m.add_cascade(label="大小", menu=sizes)
        m.add_separator()
        link = self.link_menu = tk.Menu(m, tearoff=0)
        link.add_command(label="一键识别并接上…", command=self.open_panel)
        link.add_command(label="全部断开", command=self.unlink_all)
        link.add_separator()
        for code, tool in agents.TOOLS.items():
            link.add_checkbutton(label=tool["name"], variable=self.links[code],
                                 command=lambda code=code: self.toggle_link(code))
        m.add_cascade(label="连接 AI 工具", menu=link)
        m.add_checkbutton(label="开机自动启动", variable=self.boot, command=self.toggle_boot)
        m.add_separator()
        m.add_command(label="退出", command=self.quit)
        root.after(1500, self.greet)
        self.tick()

    def save(self):
        try:
            os.makedirs(HOME, exist_ok=True)
            with open(CONFIG, "w", encoding="utf-8") as f:
                json.dump({"size": self.px, "lazy": self.lazy.get(), "quiet": self.quiet.get(), "x": int(self.x),
                           "seen": self.seen, "outfit": {k: v.get() for k, v in self.outfit.items()}}, f, ensure_ascii=False)
        except OSError:
            pass

    def quit(self):
        self.save()
        self.root.destroy()

    def toggle_link(self, code):
        want = self.links[code].get()
        try:
            agents.connect(code, want)
            self.say(f"连上啦，{agents.TOOLS[code]['note']}" if want else "已断开", 4000)
        except Exception as e:           # 配置读不懂或写不了，都不动原文件
            self.say(f"没改成，原设置没动（{type(e).__name__}）", 4000)
        self.check_links()

    def check_links(self):
        for i, (code, tool) in enumerate(agents.TOOLS.items(), 3):   # 前三项是按钮和分隔线
            on, have = agents.connected(code), agents.installed(code)
            self.links[code].set(on)
            self.link_menu.entryconfig(i, label=tool["name"] + ("" if have or on else "（没检测到）"),
                                       state="normal" if have or on else "disabled")

    def greet(self):
        """第一次打开就弹出接入面板；以后新装了工具，只提醒一句。"""
        have = [c for c in agents.TOOLS if agents.installed(c)]
        fresh = [c for c in have if c not in (self.seen or []) and not agents.connected(c)]
        first, self.seen = self.seen is None, have
        self.save()
        if first:
            self.open_panel()
        elif fresh:
            self.say(f"发现 {agents.tool_name(fresh[0])}，右键我可以接上", 5000)

    def open_panel(self):
        """接入面板：装了的默认勾好，一键全接；也能逐个勾，或手动指定位置。"""
        if self.panel and self.panel.winfo_exists():
            self.panel.destroy()
        w = self.panel = tk.Toplevel(self.root, bg=CREAM, padx=22, pady=16)
        w.title("Clawd 连接 AI 工具")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        font = (FONT, FONT_SIZE)
        text = dict(bg=CREAM, fg="#3D2B24", font=font, anchor="w")
        tk.Label(w, text="让 Clawd 知道 AI 在忙什么", **{**text, "font": (FONT, FONT_SIZE + 3, "bold")}).grid(sticky="w", columnspan=2)
        tk.Label(w, text="勾上的会接入：在它的配置里加几条钩子，改之前自动备份。\n"
                         "只在本机记状态和文件夹名，不保存对话内容，也不联网。", justify="left",
                 **{**text, "fg": "#8A7468", "font": (FONT, FONT_SIZE - 1)}).grid(sticky="w", columnspan=2, pady=(2, 10))
        picks = {}
        for code, tool in agents.TOOLS.items():
            on, have = agents.connected(code), agents.installed(code)
            v = picks[code] = tk.BooleanVar(value=on or have)
            row = w.grid_size()[1]
            tk.Checkbutton(w, text=tool["name"], variable=v, state="normal" if on or have else "disabled",
                           activebackground=CREAM, selectcolor="white", **text).grid(row=row, column=0, sticky="w")
            if on or have:
                tk.Label(w, text="已接上" if on else "检测到了", **{**text, "fg": "#4E8F5B"}).grid(row=row, column=1, sticky="e")
            else:
                tk.Button(w, text="没检测到，手动指定…", relief="flat", bg=CREAM, fg=BODY, font=(FONT, FONT_SIZE - 1), cursor="hand2",
                          command=lambda code=code: self.pick_place(code)).grid(row=row, column=1, sticky="e")
        bar = tk.Frame(w, bg=CREAM)
        bar.grid(columnspan=2, sticky="e", pady=(14, 0))
        tk.Button(bar, text="以后再说", font=font, **button_style(False), padx=14, pady=4,
                  command=w.destroy).pack(side="left", padx=8)
        tk.Button(bar, text="一键接上", font=font, **button_style(True), padx=18, pady=4,
                  command=lambda: self.apply_panel({c: v.get() for c, v in picks.items()})).pack(side="left")
        w.update_idletasks()
        l, t, r, b = work_area()
        w.geometry(f"+{(l + r - w.winfo_reqwidth()) // 2}+{(t + b - w.winfo_reqheight()) // 2}")

    def pick_place(self, code):
        name = os.path.basename(agents.TOOLS[code]["path"])
        folder = filedialog.askdirectory(parent=self.panel, title=f"选择 {agents.tool_name(code)} 放 {name} 的文件夹")
        if folder:
            agents.set_place(code, folder)
            self.open_panel()

    def apply_panel(self, picks):
        """按勾选接上或断开，最后给一份结果。"""
        done, bad = [], []
        for code, want in picks.items():
            if want == agents.connected(code):
                continue
            try:
                agents.connect(code, want)
                if want:
                    done.append(code)
            except Exception as e:       # 某一家失败不影响其他家
                bad.append(f"{agents.tool_name(code)}：没改成，原设置没动（{type(e).__name__}）")
        self.panel.destroy()
        self.hop()
        self.love = 40
        if not done and not bad:
            self.say("好嘞，设置好了", 3000)
            return
        lines = [f"{agents.tool_name(c)}：{agents.TOOLS[c]['note']}" for c in done] + bad
        self.say("接好啦！\n" * bool(done) + "\n".join(lines), 12000)

    def unlink_all(self):
        if self.panel:
            self.panel.destroy()
        for code in agents.TOOLS:
            try:
                agents.connect(code, False)
            except Exception:
                self.say(f"{agents.tool_name(code)} 没断开，原设置没动", 5000)
                return
        self.say("都断开了", 3000)

    def toggle_boot(self):
        try:
            self.say("好，开机就来陪你" if autostart(self.boot.get()) else "好，开机不自己出来了", 3000)
        except OSError as e:
            self.say(str(e) if e.errno is None else "没改成，系统不让我写", 4000)

    # ---------- 换装、表演、说话 ----------
    def wear(self, hat, glasses, extra):
        for key, name in (("hat", hat), ("glasses", glasses), ("extra", extra)):
            self.outfit[key].set(name)
        self.dressed()

    def wear_random(self):
        self.wear(random.choice(list(HATS)), random.choice(["", "", *GLASSES]), random.choice(["", *EXTRAS]))

    def dressed(self):
        self.save()
        self.hop(1.2)
        self.talk(self.outfit["hat"].get() or "click")

    def perform(self, code, asked=False):
        self.act(code, TRICKS[code][1])
        if code in tricks.MOVE:
            l, _, r, _ = work_area()          # 往宽敞的那边走
            lo, hi = self.spots(self.perch[1]) if self.perch and self.spots(self.perch[1]) else (l, r)
            self.dir = 1 if self.x + self.w / 2 < (lo + hi) / 2 else -1
        if asked or random.random() < 0.4:
            self.talk(code, asked)

    def talk(self, kind, asked=True):
        """说一句应景的话；asked 为 False 表示它自己想说，安静模式下就不说。"""
        if asked or not (self.quiet.get() or self.bubble):
            self.say(random.choice(SAY[kind]), 2200)

    def chatter(self):
        """隔几分钟自己嘀咕一句，看时间和打扮说话。"""
        if time.time() < self.next_chat or self.mode or self.grab or self.agent or self.napping:
            return
        self.next_chat = time.time() + random.uniform(150, 420)
        h = time.localtime().tm_hour
        now = ("night" if h >= 23 or h < 5 else "morning" if 6 <= h < 10 else "noon" if 11 <= h < 13
               else "evening" if 18 <= h < 21 else "chat")
        self.talk(random.choice(["chat", now, self.outfit["hat"].get() or "chat"]), False)

    # ---------- 尺寸与动作 ----------
    def resize(self):
        self.w, self.h = COLS * self.px, ROWS * self.px
        self.foot = GROUND * self.px
        self.cv.config(width=self.w, height=self.h)

    def set_size(self):
        foot, mid = self.y + self.foot, self.x + self.w / 2
        self.px = self.size.get()
        self.resize()
        self.x, self.y = mid - self.w / 2, foot - self.foot
        self.was = self.x, self.y
        self.save()

    def stay(self):
        if self.lazy.get() and self.state in tricks.MOVE:
            self.act("idle", 60)
        self.save()

    def act(self, state, frames):
        self.state, self.left = state, frames
        self.napping = False

    def hop(self, power=1.7):
        """先蹲一下再跳。"""
        if not self.mode and self.grab is None and not self.wind:
            self.wind, self.power = 4, power

    def choose(self):
        calm = self.lazy.get()
        s = random.choices(["idle", "walk", "wave", "fly", "trick", "fidget"],
                           [5, 0 if calm else 5, 0.7, 0 if calm else 0.6, 2, 1.6])[0]
        if s == "trick":
            pool = [code for code in TRICKS if not (calm and code in tricks.MOVE)]
            self.perform(random.choice(pool + list(FAVORITES.get(self.outfit["hat"].get(), ())) * 4))
            return
        if s == "fidget":
            code = random.choice(list(tricks.FIDGETS))
            self.act(code, tricks.FIDGETS[code])
            return
        if s == "fly":
            self.act("idle", 60)
            if self.perch:
                self.bail()
            elif self.ledges():
                self.fly_up()
            return
        if s == "walk":
            self.dir = random.choice((-1, 1))
        self.act(s, random.randint(*{"idle": (60, 150), "walk": (90, 260), "wave": (60, 90)}[s]))

    # ---------- 飞行 ----------
    def set_mode(self, mode, vy=0.0):
        self.mode, self.vy, self.mt = mode, vy, 0
        if mode in ("jet", "chute") and random.random() < 0.6:
            self.talk(mode, False)

    def spots(self, rect):
        """在这条顶边上，身体中心能站的范围；站不下返回 None。"""
        l, t, r, b = work_area()
        m = self.px * 6
        lo, hi = max(rect[0] + m, l + self.w / 2), min(rect[2] - m, r - self.w / 2)
        # 顶边要在屏幕里，并且上面放得下它（最大化的窗口就站不了）
        return (lo, hi) if lo <= hi and t + self.px * 9 <= rect[1] < b - self.px * 4 else None

    @staticmethod
    def shown(wins, i, x):
        """第 i 个窗口的顶边在 x 处没被前面的窗口挡住。"""
        y = wins[i][1][1]
        return not any(r[0] <= x < r[2] and r[1] <= y < r[3] for _, r in wins[:i])

    def ledges(self):
        """所有能站的地方：[(句柄, 顶边高度, 落点 x)]。"""
        wins, out = list_windows(), []
        for i, (hwnd, rect) in enumerate(wins):
            span = self.spots(rect)
            if span:
                xs = [x for x in (span[0] + (span[1] - span[0]) * k / 8 for k in range(9)) if self.shown(wins, i, x)]
                if xs:
                    out.append((hwnd, rect, xs))
        return out

    def launch(self, hwnd=None, rect=None, x=None):
        """发射。给了窗口就落到它顶上，没给就冲上高空再跳伞。"""
        self.goal = (hwnd, x - rect[0]) if hwnd else None
        _, top, _, b = work_area()
        self.apex = min(self.y, top + (b - top) * 0.12)
        self.perch = self.skip = None
        self.act("idle", 60)
        self.set_mode("jet")

    def fly_up(self):
        """飞上随便一个比现在高的窗口，没有就直冲高空。"""
        if self.mode or self.grab:
            return
        foot = self.y + self.foot
        up = [w for w in self.ledges() if w[1][1] < foot - self.px * 4]
        if up:
            hwnd, rect, xs = random.choice(up)
            self.launch(hwnd, rect, random.choice(xs))
        else:
            self.launch()

    def bail(self):
        """从窗口上跳伞下去。"""
        if self.mode or self.grab:
            return
        if not self.perch:
            self.say("我就在地上呀")
            return
        self.skip, self.perch = self.perch[0], None
        self.set_mode("chute", -0.9 * self.px)

    def let_go(self):
        """拖动后松手：往上甩就发射，松在窗口上就飞上它的顶边，否则跳伞。"""
        self.perch = self.skip = None
        cx, foot = self.x + self.w / 2, self.y + self.foot
        (t0, y0), (t1, y1) = self.trail[0], self.trail[-1]
        flung = time.time() - t1 < 0.1 and t1 - t0 > 0.02 and (y1 - y0) / (t1 - t0) < -900
        wins = list_windows()
        under = next((w for w in wins if w[1][0] <= cx < w[1][2] and w[1][1] < foot - self.px * 5 <= w[1][3]), None)
        for hwnd, rect, xs in self.ledges():
            if under and hwnd == under[0]:
                return self.launch(hwnd, rect, min(xs, key=lambda x: abs(x - cx)))
        if flung:
            self.launch()
            up = [w for w in self.ledges() if w[1][1] < foot - self.px * 4]
            if up:
                hwnd, rect, xs = min(up, key=lambda w: min(abs(x - cx) for x in w[2]))
                self.launch(hwnd, rect, min(xs, key=lambda x: abs(x - cx)))
            return
        self.set_mode("chute" if work_area()[3] - foot > self.px * 10 else "air")

    def step_jet(self):
        if self.mt < 14:                      # 点火，原地抖一抖
            self.x += (-1, 1)[self.mt % 2] * self.px * 0.2
            return
        rect = window_rect(self.goal[0]) if self.goal else None
        if self.goal and not (rect and self.spots(rect)):
            self.set_mode("chute")            # 目标窗口没了
            return
        target = rect[1] - self.foot - self.px * 4 if rect else self.apex
        if rect:
            lo, hi = self.spots(rect)
            gap = min(max(rect[0] + self.goal[1], lo), hi) - self.w / 2 - self.x
        else:
            gap = 0
        self.vy = max(self.vy - 0.12 * self.px, -2.6 * self.px)
        rest = self.y - target
        speed = min(-self.vy, max(rest * 0.18, 0.4 * self.px))
        self.y = max(target, self.y - speed) if rest > 0 else min(target, self.y + self.px * 2)
        # 越接近目标高度，横向靠得越快
        self.x += max(-2.5 * self.px, min(2.5 * self.px, gap * 0.12)) if abs(gap) > 1 else gap
        if abs(self.y - target) < 1 and abs(gap) <= self.px * 0.5:
            self.goal = None
            if rect:
                self.set_mode("air")
            else:
                self.set_mode("chute")
        elif self.mt > 400:
            self.set_mode("chute")

    def step_fall(self):
        before = self.y + self.foot
        if self.mode == "chute" and self.mt > 10:
            self.vy += (0.95 * self.px - self.vy) * 0.2       # 开伞后匀速
            self.x += math.sin(self.mt / 14) * self.px * 0.22
        else:
            self.vy += 0.16 * self.px
        self.y += self.vy
        foot, cx = self.y + self.foot, self.x + self.w / 2
        b = work_area()[3]
        land = None
        if self.perch:                        # 在窗口上小跳，落回原处
            land = (self.perch[1][1], self.perch)
        elif self.vy > 0:
            wins = list_windows()
            for i, (hwnd, rect) in enumerate(wins):
                span = self.spots(rect)
                if (hwnd != self.skip and span and span[0] <= cx <= span[1]
                        and before - 1 <= rect[1] <= foot and self.shown(wins, i, cx)):
                    land = (rect[1], (hwnd, rect))
                    break
        if land is None:
            land = (b, None)
        if foot >= land[0]:
            if land[1] and land[1] != self.perch and random.random() < 0.6:
                self.talk("land", False)
            self.y, self.perch, self.skip, self.lost = land[0] - self.foot, land[1], None, 0
            self.rig.kick(-0.05 - min(0.13, self.vy / self.px * 0.05))   # 落地压扁
            self.set_mode(None)

    def ride(self):
        """窗口动它也跟着动；窗口关了或被挡住就跳伞。"""
        if not self.perch:
            return
        hwnd, old = self.perch
        rect = window_rect(hwnd)
        span = rect and self.spots(rect)
        if span and self.t % 10 == 0:
            wins = list_windows()
            i = next((i for i, w in enumerate(wins) if w[0] == hwnd), None)
            ok = i is not None and self.shown(wins, i, self.x + self.w / 2)
            self.lost = 0 if ok else self.lost + 1
        if not span or self.lost >= 2:
            self.perch, self.lost = None, 0
            if self.mode != "air":
                self.set_mode("chute", -0.5 * self.px)
            return
        self.perch = (hwnd, rect)
        self.x += rect[0] - old[0]
        self.x = min(max(self.x, span[0] - self.w / 2), span[1] - self.w / 2)
        if self.mode == "air":
            self.y += rect[1] - old[1]

    def sense(self):
        """每秒看几次：Claude Code 在干嘛、人还在不在。"""
        if fullscreen() != self.hidden:       # 全屏时躲起来，不挡画面
            self.hidden = not self.hidden
            self.hush()
            self.root.withdraw() if self.hidden else self.root.deiconify()
        before = self.agent
        self.agent, news = read_agents()
        if self.agent != before:
            self.style = random.randrange(6)
        for f, ts, s, tool, name in news:
            if (f, ts) not in self.told:
                self.told.add((f, ts))
                name = name if len(name) <= 16 else name[:15] + "…"
                who = " · ".join(v for v in (agents.tool_name(tool), name) if v)
                self.say(f"{who} " + {"done": "搞定啦！", "alert": "在等你确认", "fail": "出错停下了"}[s], 5000)
                self.hop()
        self.chatter()
        away = away_seconds()
        if self.napping and (self.agent or away < 2):
            self.act("idle", 60)
            self.hop(1.2)
            if not self.agent:
                self.talk("wake", False)
        elif not self.agent and away > SLEEP_AFTER and self.state != "sleep":
            self.state, self.napping = "sleep", True

    # ---------- 鼠标 ----------
    def press(self, e):
        self.grab, self.moved = (e.x, e.y), False
        self.start = (e.x_root, e.y_root)
        self.trail = [(time.time(), e.y_root)]

    def drag(self, e):
        if self.grab is None:
            return
        if abs(e.x_root - self.start[0]) + abs(e.y_root - self.start[1]) > 5:
            self.moved, self.wind = True, 0
        if self.moved:
            if len(self.trail) == 1 and random.random() < 0.5:
                self.talk("grab", False)
            self.perch = self.goal = None
            self.set_mode(None)
            now = time.time()
            self.trail = [p for p in self.trail if now - p[0] < 0.12] + [(now, e.y_root)]
            self.x, self.y = e.x_root - self.grab[0], e.y_root - self.grab[1]

    def release(self, _):
        if self.grab is None:
            return
        self.grab = None
        if self.moved:
            self.let_go()
            self.save()
            return
        now = time.time()
        self.clicks = [c for c in self.clicks if now - c < 3] + [now]
        if len(self.clicks) >= 5:
            self.clicks = []
            self.act("dizzy", 110)
            self.talk("poke")
            return
        self.act("idle", 60)
        self.love = 40
        self.hop()
        hat = self.outfit["hat"].get()
        self.talk(hat if hat and random.random() < 0.4 else "click")

    def popup(self, e):
        self.check_links()
        try:
            self.boot.set(autostart())
        except OSError:
            pass
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    # ---------- 气泡 ----------
    def say(self, text, ms=1800):
        self.hush()
        if self.hidden:
            return
        b = self.bubble = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        tk.Label(b, text=text, justify="left", font=(FONT, FONT_SIZE + 1), bg=CREAM, fg="#3D2B24",
                 padx=10, pady=5, highlightthickness=2, highlightbackground=BODY).pack()
        b.update_idletasks()
        self.place_bubble()
        self.bubble_job = self.root.after(ms, self.hush)

    def hush(self):
        if self.bubble_job:
            self.root.after_cancel(self.bubble_job)
            self.bubble_job = None
        if self.bubble:
            self.bubble.destroy()
            self.bubble = None

    def place_bubble(self):
        l, _, r, _ = work_area()
        bw, bh = self.bubble.winfo_reqwidth(), self.bubble.winfo_reqheight()
        bx = min(max(int(self.x + self.w / 2 - bw / 2), l), r - bw)
        self.bubble.geometry(f"+{bx}+{int(self.y - bh)}")

    # ---------- 主循环 ----------
    def tick(self):
        """按真实时间走：动作每秒 30 步，画面每秒 60 次，中间的位置插出来。"""
        now = time.perf_counter()
        self.clock, self.last = min(self.clock + (now - self.last) * STEP, 4), now
        while self.clock >= 1:
            self.clock -= 1
            self.step()
        self.frac = self.clock
        self.draw()
        self.move()
        rate = 20 if self.hidden else 30 if self.state == "sleep" and not self.agent else FPS
        self.root.after(max(1, round((now + 1 / rate - time.perf_counter()) * 1000)), self.tick)

    def move(self):
        """把窗口挪到两步之间的位置。"""
        x, y = self.x, self.y
        if self.grab is None and abs(x - self.was[0]) + abs(y - self.was[1]) < self.px * 9:
            x, y = (a + (b - a) * self.frac for a, b in zip(self.was, (x, y)))
        spot = f"{self.w}x{self.h}+{round(x)}+{round(y)}"
        if spot != self.spot:
            self.spot = spot
            self.root.geometry(spot)
            if self.bubble:
                self.place_bubble()

    def step(self):
        self.vel = (self.x - self.was[0]) / self.px, (self.y - self.was[1]) / self.px     # 上一步实际挪了几格，拖动也算
        self.was = self.x, self.y
        self.t += 1
        self.love = max(0, self.love - 1)
        if self.t % 8 == 0:
            self.sense()
        l, top, r, b = work_area()
        if self.grab is None:
            self.ride()
            self.mt += 1
            if self.wind:
                self.wind -= 1
                if not self.wind and not self.mode:
                    self.rig.kick(0.12)
                    self.set_mode("air", -self.power * self.px)
            if self.mode == "jet":
                self.step_jet()
            elif self.mode:
                self.step_fall()
            else:
                self.y = (self.perch[1][1] if self.perch else b) - self.foot
                if self.agent:
                    if self.agent in ("done", "alert") and self.t % 45 == 0:
                        self.hop(0.9)
                elif not self.napping:
                    self.left -= 1
                    if self.left <= 0:
                        self.choose()
                    if self.state in tricks.MOVE and not self.mode:
                        lo, hi = l, r - self.w
                        if self.perch:
                            lo, hi = (v - self.w / 2 for v in self.spots(self.perch[1]))
                        step = tricks.MOVE[self.state]
                        self.x += self.dir * self.px * (step(self.progress(self.state)) if callable(step) else step)
                        if self.x <= lo or self.x >= hi:
                            self.dir = 1 if self.x <= lo else -1
                            self.x = min(max(self.x, lo), hi)
            self.x = min(max(self.x, l), r - self.w)
        if self.t % 60 == 0:
            self.root.attributes("-topmost", True)

    # ---------- 绘制（单位：格） ----------
    def box(self, x, y, w, h, color):
        p = self.px
        dx, dy, turn = self.pose
        if turn % 4:                          # 绕身体中心转，turn 是几个 90 度，可以是小数
            a = turn * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            pts = []
            for u, v in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
                u, v = u - 9, v - 12.5
                pts += [round((9 + u * ca - v * sa + dx) * p), round((12.5 + u * sa + v * ca + dy) * p)]
            self.cv.create_polygon(*pts, fill=color, width=0)
            return
        x, y = x + dx, y + dy
        if not self.soft:
            self.cv.create_rectangle(round(x * p), round(y * p), round((x + w) * p), round((y + h) * p),
                                     fill=color, width=0)
            return
        # 歪的时候切成一行行错开，像素画就是这么斜的
        n = max(1, round(h / 0.75)) if abs(self.rig.lean.x) * h > 0.8 else 1
        for i in range(n):
            y0, y1 = y + h * i / n, y + h * (i + 1) / n
            mid = (y0 + y1) / 2
            x0, x1 = self.rig.place(x, mid)[0], self.rig.place(x + w, mid)[0]
            self.cv.create_rectangle(round(x0 * p), round(self.rig.place(x, y0)[1] * p),
                                     round(x1 * p), round(self.rig.place(x, y1)[1] * p), fill=color, width=0)

    def progress(self, code):
        """这个表演做到哪了，0~1。"""
        return 1 - min(1, max(0, (self.left - self.frac) / (TRICKS[code][1] if code in TRICKS else tricks.FIDGETS[code])))

    def worn(self, slot):
        return next(items for _, key, items in SLOTS if key == slot).get(self.outfit[slot].get(), ())

    def line(self, pts, color, wide=0.4):
        p = self.px
        if self.soft:
            pts = [self.rig.place(*q) for q in pts]
        self.cv.create_line(*[v * p for q in pts for v in q], fill=color, width=max(1, round(p * wide)))

    def gaze(self):
        """眼睛朝鼠标方向偏多少格。"""
        dx = self.root.winfo_pointerx() - (self.x + self.w / 2)
        dy = self.root.winfo_pointery() - (self.y + self.h * 0.7)
        d = math.hypot(dx, dy)
        return (0, 0) if d < self.w / 2 else (dx / d, dy / d * 0.6)

    def draw(self):
        self.cv.delete("all")
        t = motion.Frame(self.t + self.frac)
        rig, p = self.rig, self.px
        held = self.grab is not None and self.moved
        flying = held or self.mode is not None
        s = self.agent or self.state
        asleep = s == "sleep" and not flying
        walking = s == "walk" and not flying
        trick = s if (s in TRICKS or s in tricks.FIDGETS) and not flying else None
        k = self.progress(trick) if trick else 0
        rig.begin(t, (s, flying))

        # 身体该是什么姿势，交给弹簧去追
        vx, vy = self.vel
        if flying:
            tall, lean, face = 1, 0, 0
            if held:
                lean = max(-2.6, min(2.6, vx * 1.1))
            elif self.mode == "jet":
                tall, lean = (0.9 if self.mt < 14 else 1.08), max(-1.8, min(1.8, vx * 0.9))
                face = max(-1, min(1, vx))
            elif self.mode == "chute" and self.mt > 10:
                lean = -math.sin(self.mt / 14) * 1.3
            else:
                tall = 1 + min(0.2, abs(vy) * 0.12)
        else:
            tall, lean, face = motion.drive(self, s, trick, t, k)
        if self.wind:
            tall = 0.7
        rig.base = 9 if flying else GROUND     # 离地时绕着头晃，站着时绕着脚晃
        if trick in tricks.SOLO:
            rig.tall.snap(1)
            rig.lean.snap(0)
        rig.follow(rig.tall, tall)
        rig.follow(rig.lean, lean)
        face = rig.follow(rig.face, face)
        rig.follow(rig.hat, min(1.3, max(0, vy * 0.7)) if flying and not held else 0)
        rig.follow(rig.swing, -rig.lean.v * 5 - (vx * 1.2 if flying or s in tricks.MOVE else 0))

        leg = 1 if asleep else 2
        top = GROUND - leg - 7
        self.soft = trick not in tricks.SOLO

        if self.mode == "jet" and not held:
            self.draw_jet(t, top)
        elif self.mode == "chute" and self.mt > 10 and not held:
            self.draw_chute(top)

        if trick in tricks.SOLO:
            tricks.SOLO[trick](self, t, k, top)
            self.draw_love()
            return
        if trick in tricks.BACK:
            tricks.BACK[trick](self, t, k, top)
        self.pose = tricks.POSE[trick](self, t, k) if trick in tricks.POSE else (0, 0, 0)

        self.draw_legs(s, t, leg, walking, held, flying, face)
        if self.outfit["extra"].get() == "披风":
            fast = flying or s in tricks.MOVE
            sway = math.sin(t / (3 if fast else 12)) * (0.8 if fast else 0.3) + rig.swing.x * 0.5
            self.box(2, top + 1, 14, 5.5, "#8E1F2F")
            self.box(1.5 + sway, top + 4, 15, GROUND - top - 4.6, "#A82836")
        self.box(3, top, 12, GROUND - leg - top, BODY)
        side = abs(face) * 2.3                 # 侧过身时，后面露出一条深色的侧面
        if side > 0.3:
            self.box(3 if face > 0 else 15 - side, top, side, GROUND - leg - top, SHADE)

        # 两只钳子
        ly = ry = top + 3
        if self.mode == "jet" and not held:
            ly = ry = top + 3.6 + math.sin(t / 2) * 0.3
        elif self.mode == "chute" and self.mt > 10 and not held:
            ly = ry = top
        elif held:
            ly, ry = top + 1 + math.sin(t / 1.7) * 1.4, top + 1 - math.sin(t / 1.7) * 1.4
        elif flying:                          # 跳起来时钳子举过头，像兔耳朵
            ly = ry = top - 1.4 if vy < 0.2 else top + 0.4
        elif self.wind:
            ly = ry = top + 4.6
        elif s == "done":
            ly = ry = top - 0.6 + math.sin(math.pi * t / 4) * 0.9
        elif s == "wave":
            ry = top - 0.8 + math.sin(math.pi * t / 6) * 1.4
        elif s == "dance":
            swing = math.sin(math.pi * t / 18) * 2.6
            ly, ry = top + 1.8 + swing, top + 1.8 - swing
        elif s == "stretch":
            ly = ry = top + 4.5 if k < 0.15 else top - 1.2
        elif walking:
            swing = math.sin(math.pi * t / 10) * 0.8
            ly, ry = top + 3 + swing, top + 3 - swing
        elif trick in tricks.HANDS:
            ly, ry = tricks.HANDS[trick](self, t, k, top)
        ly, ry = (top + rig.follow(q, v - top) for q, v in zip(rig.arms, (ly, ry)))
        if (trick in (None, "dance", "stretch") or trick in tricks.HANDS) and (s != "work" or flying):
            tuck = abs(face) * 0.7             # 侧身时，远的那只收进去一点
            self.box(1 + (tuck if face < 0 else 0), ly, 2.2, 2, SHADE if face > 0.35 else BODY)
            self.box(14.8 - (tuck if face > 0 else 0), ry, 2.2, 2, SHADE if face < -0.35 else BODY)

        self.draw_eyes(s, t, top, asleep, walking, tricks.LOOK[trick](t, k) if trick in tricks.LOOK else None, face, flying)
        for _, key, items in SLOTS[::-1]:     # 配饰、眼镜、帽子
            for x, y, w, h, color in items.get(self.outfit[key].get(), ()):
                if key == "hat":              # 帽子慢半拍：越高的地方甩得越远，下落时会飘起来
                    x += max(-1.6, min(1.6, rig.swing.x)) * max(0, -y) / 4
                    y -= rig.hat.x
                elif key == "glasses" or w < 5:
                    x += face * 0.9
                self.box(x, top + y, w, h, color)
        self.pose = (0, 0, 0)
        if trick in tricks.FRONT:
            tricks.FRONT[trick](self, t, k, top)
        elif trick:
            self.draw_trick(trick, t, top)
        if not held and self.mode not in ("jet", "chute"):
            self.draw_prop(s, t, top, flying)

        self.soft = False
        self.draw_love()
        if asleep:
            for i in range(3):                # 一串 z 慢慢往上飘
                u = (t / 80 + i / 3) % 1
                self.cv.create_text((11.5 + u * 5 + math.sin(u * 7) * 0.5) * p, (8 - u * 7) * p, text="z",
                                    fill=CREAM if self.outfit["hat"].get() else BODY,
                                    font=(MONO, -max(1, int(p * (1.2 + u * 1.8))), "bold"))

    def draw_legs(self, s, t, leg, walking, held, flying, face):
        """四条腿，每条三节，迈步时膝盖会弯。"""
        splay = max(0, 0.93 - self.rig.tall.x) * 5       # 压扁时腿往外撇
        for i, x in enumerate((4, 6, 11, 13)):
            dx = (i - 1.5) * splay * 0.6
            up = 0
            if walking:                       # 步幅和走的速度对得上，脚不打滑
                a = math.pi * t / 10 + (0, 2.2, 3.6, 5.4)[i]
                dx, up = -math.cos(a) * 1.1 * self.dir, max(0, math.sin(a)) * 0.9
            elif held:
                a = t / 2.2 + i * 1.7
                dx, up = math.sin(a) * 0.9 - self.rig.lean.x * 0.3, max(0, math.cos(a)) * 0.6
            elif flying:
                dx = (i - 1.5) * 0.35 * math.sin(t / 3)
            elif s == "dance":                # 重心在哪边，另一边的腿就点一下
                w = math.sin(math.pi * t / 18)
                up = max(0, w if i < 2 else -w) * 0.8
                dx += (-0.5 if i < 2 else 0.5) * up
            color = SHADE if face > 0.5 and i == 0 or face < -0.5 and i == 3 else BODY
            foot, hip = GROUND - up, GROUND - leg - 0.6
            for j in range(3):
                y0, y1 = hip + (foot - hip) * j / 3, hip + (foot - hip) * (j + 1) / 3
                self.box(x + dx * (0, 0.35, 1)[j], y0, 1, y1 - y0, color)

    def draw_love(self):
        if self.love:
            y = 1 + self.love / 40 * 3
            for dx, dy, w in ((0, 0, 1), (2, 0, 1), (0, 0.5, 3), (0.5, 1.5, 2), (1, 2, 1)):
                self.box(14 + dx, y + dy, w, 1, HEART)

    def note(self, x, y, color):
        """一个小音符。"""
        self.box(x, y + 1.4, 1, 0.8, color)
        self.box(x + 0.8, y, 0.35, 2, color)
        self.box(x + 0.8, y, 1, 0.5, color)

    def draw_trick(self, s, t, top):
        hand = lambda x, y: self.box(*self.rig.hand(x, y), 2, 2, BODY)
        beat = motion.beat
        if s in ("dance", "guitar"):          # 飘音符
            for i, (x, c) in enumerate(((0.2, "#5B8DEF"), (15.6, HEART))):
                self.note(x + math.sin(t / 8 + i) * 0.3, 6 - (t / 9 + i * 3) % 6, c)
        if s == "guitar":
            self.box(11, top + 3.6, 6, 0.9, "#6B4226")
            self.box(16.5, top + 3.2, 1.2, 1.7, "#4A2E1A")
            self.box(5, top + 2.9 + 1.2, 4, 3.4, "#7A2E1D")
            self.box(8.5, top + 4.4, 3, 2.6, "#7A2E1D")
            self.box(7.4, top + 5, 1.5, 1.5, "#F2C14E")
            hand(5.4 + beat(t, 5) * 1.6, top + 5)
            hand(13.6 - beat(t, 15) * 1.4, top + 3.4)
        elif s == "lasso":                    # 头顶转绳圈
            hand(1, top + 3)
            hand(15, top - 1)
            p, a = self.px, t / 4
            cx, rx = 10 + math.cos(a) * 0.8, 6
            pts = [((cx + math.cos(k * math.tau / 20) * rx) * p, (1.9 + math.sin(k * math.tau / 20) * 1.3) * p)
                   for k in range(21)]
            wide = max(1, round(p * 0.4))
            self.cv.create_line(*[v for q in pts for v in q], fill="#D9B36C", width=wide)
            end = pts[int(a * 3) % 20]
            self.cv.create_line(16 * p, (top - 0.5) * p, *end, fill="#D9B36C", width=wide)
        elif s == "read":
            turn = t % 70
            self.box(4.2, top + 4.3, 9.6, 4, "#3B6FB5")
            self.box(4.7, top + 4, 4.2, 3.8, CREAM)
            self.box(9.1, top + 4, 4.2, 3.8, CREAM)
            for k in range(3):
                self.box(5.2, top + 4.7 + k, 3, 0.35, "#B8B0A4")
                self.box(9.7, top + 4.7 + k, 3, 0.35, "#B8B0A4")
            if turn < 10:                     # 翻页
                self.box(12.5 - turn * 0.75, top + 3.6, 1.2, 4, "#EDE6DC")
            hand(2.8, top + 5)
            hand(13.2, top + 5)
        elif s == "coffee":
            sip = t // 35 % 3 == 2
            u = t % 105
            near = motion.ease((u - 58) / 12) * (1 - motion.ease((u - 97) / 8))     # 端到嘴边再放下
            x, y = 11 - near * 3, top + 5 - near * 1.4
            hand(1, top + 3)
            self.box(x, y, 3, 2.8, CREAM)
            self.box(x, y, 3, 0.6, "#6B4226")
            self.box(x - 0.8, y + 0.7, 0.8, 1.4, CREAM)
            hand(x + 2.5, y + 0.6)
            if not sip:
                for i in range(2):
                    self.box(x + 0.6 + i * 1.3 + math.sin(t / 6 + i) * 0.3, y - 1.2 - (t / 10 + i) % 2, 0.5, 0.9, "#DCDCE0")
        elif s == "snack":
            left = 3 - min(3, t // 50 % 4)    # 越咬越小
            chew = beat(t, 5)
            hand(1, top + 3)
            self.box(8, top + 4.6, 2, 0.5 + chew * 0.5, EYE)
            if left:
                self.box(10, top + 4, left * 1.1, 3, "#F0CF94")
                self.box(10.4, top + 4.6, 0.6, 0.6, "#5A3A22")
                if left > 1:
                    self.box(11.4, top + 5.8, 0.6, 0.6, "#5A3A22")
                for i in range(3):            # 掉渣
                    self.box(9 + i, top + 6 + (t / 6 + i) % 3, 0.4, 0.4, "#F0CF94")
            hand(10 + left * 1.1, top + 4.6)
        elif s == "lift":                     # 杠铃
            y = top + 1 - motion.ease(beat(t, 18) * 1.6 - 0.3) * 4.5
            if self.outfit["hat"].get():
                y -= 2 * beat(t, 18)
            self.box(0.5, y + 0.8, 17, 0.5, "#9AA1AC")
            for x in (0, 16.6):
                self.box(x, y - 0.6, 1.4, 3.4, "#3A3F47")
            hand(1.6, y + 0.4)
            hand(14.4, y + 0.4)
            for x in (1.9, 15):               # 伸长的胳膊
                self.box(x, min(y + 1, top + 3), 1.1, abs(top + 3 - y) + 1, BODY)
            if not t // 18 % 2:
                self.box(15.8, top - 1.5, 0.6, 1, "#7FB6F0")
        elif s == "bubbles":
            hand(1, top + 3)
            hand(14, top + 3.6)
            self.box(12, top + 4, 2.4, 0.4, "#5FB58A")
            p = self.px
            for i in range(5):
                k = (t / 70 + i / 5) % 1
                x, y, r = 12 + math.sin(k * 5 + i) * 3 * k, top + 3.5 - k * 10, 0.5 + k * 0.9
                x = min(x, COLS - r - 0.2)
                self.cv.create_oval((x - r) * p, (y - r) * p, (x + r) * p, (y + r) * p, outline="#8FC7F5",
                                    width=max(1, p // 4))
                self.box(x - r * 0.4, y - r * 0.5, 0.4, 0.4, CREAM)

    def draw_jet(self, t, top):
        """背后两个燃料罐，点火后喷火。"""
        beat = motion.beat
        for x in (1.2, 14.8):
            self.box(x + 0.5, top - 1, 1, 1, "#C0392B")
            self.box(x, top, 2, 5.5, "#B9C0CA")
            self.box(x, top + 1.2, 2, 0.6, "#7C8694")
            self.box(x + 0.4, top + 5.5, 1.2, 0.7, "#4A4F57")
            n = (1.5 if self.mt < 14 else 4.5) + beat(t, 2) + math.sin(t * 1.9 + x) * 0.4
            y = top + 6.2
            self.box(x, y, 2, n * 0.5, "#F2B430")
            self.box(x + 0.4, y + n * 0.5, 1.2, n * 0.5, "#E8642C")
            self.box(x + 0.6, y, 0.8, n * 0.35, CREAM)

    def draw_chute(self, top):
        """红白条纹伞，两根绳子拉到钳子上。"""
        k = motion.ease((self.mt + self.frac - 10) / 8)        # 慢慢撑开
        p, half = self.px, 9 * k
        for x0, x1 in ((9 - half + 0.3, 2), (9 + half - 0.3, 16), (9 - half / 3, 2), (9 + half / 3, 16)):
            self.cv.create_line(x0 * p, 4 * p, x1 * p, (top + 1) * p, fill="#E9E2D8", width=max(1, p // 4))
        for row, w in ((0, 0.45), (1, 0.75), (2, 0.92), (3, 1)):
            for i in range(6):
                self.box(9 + (i - 3) * half * w / 3, row, half * w / 3, 1, ("#E8456B", CREAM)[i % 2])

    def draw_eyes(self, s, t, top, asleep, walking, look=None, face=0, flying=False):
        gx, gy = 0, 0
        if look:
            mood, gx, gy = look
            s = {"happy": "done", "shut": "stretch"}.get(mood, s)
        elif walking or s in tricks.MOVE:
            gx = self.dir
        elif s in ("idle", "wave", "alert"):
            gx, gy = self.gaze()
        elif s == "think":
            gx, gy = 0.7, -0.6
        elif s == "work":
            gx, gy = (-0.4, 0.4)[t // 12 % 2], 0.3
        elif s == "juggle":
            gx, gy = math.sin(t / 6) * 0.7, -0.6
        elif s in ("read", "guitar", "snack"):
            gx, gy = math.sin(t / 10) * 0.5 if s == "read" else 0, 0.5
        elif s in ("bubbles", "lasso"):
            gx, gy = 0.6, -0.5
        ex, ey = self.rig.eyes
        gx, gy = self.rig.follow(ex, gx * (1 - abs(face) * 0.6)) + face * 0.9, self.rig.follow(ey, gy)
        tall = 2 + min(1.2, max(0, self.rig.tall.x - 1.04) * 9)      # 身子拉长时瞪大眼
        for x in (5, 12) if not look or look[0] != "none" else ():
            if s == "dizzy":          # 转圈圈
                a = t / 4
                self.box(x - 0.6, top + 1.6, 2.2, 2.2, CREAM)
                self.box(x + 0.1 + math.cos(a) * 0.7, top + 2.3 + math.sin(a) * 0.7, 0.8, 0.8, EYE)
            elif s == "stretch" or s == "lift" and not t // 18 % 2 or s == "coffee" and t // 35 % 3 == 2:
                self.box(x - 0.5 + face * 0.9, top + 3, 2, 0.5, EYE)
            elif s == "error":          # ×  ×
                for i, j in ((0, 0), (2, 0), (1, 1), (0, 2), (2, 2)):
                    self.box(x - 0.4 + i * 0.6, top + 1.8 + j * 0.6, 0.6, 0.6, EYE)
            elif s == "done":         # ^  ^
                for i, j in ((0, 1), (1, 0), (2, 1)):
                    self.box(x - 0.5 + face * 0.9 + i * 0.7, top + 2 + j * 0.7, 0.7, 0.7, EYE)
            elif asleep:
                self.box(x - 0.5 + face * 0.9, top + 3, 2, 0.5, EYE)
            else:                             # 眨眼时合上再睁开
                u = t % 110
                h = max(0.4, tall * min(1, abs(u - 3) / 3)) if not flying else tall
                self.box(x + gx, top + 3 + gy - h / 2, 1, h, EYE)

    def draw_prop(self, s, t, top, flying):
        if s == "work" and not flying and self.style % 3:
            (tricks.hammer if self.style % 3 == 1 else tricks.write)(self, t, top)
        elif s == "work" and not flying:      # 抱着笔记本敲键盘
            self.box(4.5, GROUND - 4.2, 9, 3.7, "#4A4F57")
            self.box(8.5, GROUND - 2.8, 1, 1, "#C9CED6")
            self.box(3.5, GROUND - 0.6, 11, 0.6, "#2F333A")
            a = motion.beat(t, 4)
            self.box(2, GROUND - 3 + a, 2.5, 2, BODY)
            self.box(13.5, GROUND - 2 - a, 2.5, 2, BODY)
        elif s == "think" and self.style % 3:
            (tricks.hourglass if self.style % 3 == 1 else tricks.bulb)(self, t)
        elif s == "think":                    # 想事情的泡泡
            self.box(12, 5.6, 1, 1, CREAM)
            self.box(8, 1, 9, 4, CREAM)
            for i in range(t // 10 % 4):
                self.box(9.5 + i * 2.3, 2.5, 1.2, 1.2, BODY)
        elif s == "juggle":                   # 抛三个球
            for i, c in enumerate(("#5B8DEF", "#F2C14E", "#5FB58A")):
                a = t / 9 + i * math.tau / 3
                self.box(8.2 + 6 * math.cos(a), 4 + 2.8 * math.sin(a), 1.6, 1.6, c)
        elif s == "alert" and t // 8 % 4:     # 感叹号
            x = 0.3 if self.outfit["hat"].get() else 8     # 戴帽子时挪到旁边
            self.box(x, 0.5, 2, 4, "#F2B430")
            self.box(x, 5.2, 2, 1.6, "#F2B430")
        elif s == "error":                    # 冒烟
            for i in range(3):
                k = (t / 12 + i) % 3
                self.box(8 + (i - 1) * 2.5, 6 - k * 2, 1.4, 1.4, "#8C8C8C")
        elif s == "done" and self.style % 2 and not flying:
            tricks.trophy(self, t, top)
        elif s == "done":                     # 彩纸
            for i in range(8):
                y = (t * 0.2 + i * 2.7) % 8
                self.box(1 + i * 2.1, y, 0.8, 0.8, ("#5B8DEF", "#F2C14E", "#5FB58A", HEART)[i % 4])
        elif s == "sweep" and not flying:     # 扫地
            d = math.sin(t / 5) * 1.2
            self.box(15.5 + d / 2, top, 0.8, 6, "#9A6B3F")
            self.box(14.5 + d, GROUND - 3, 3, 3, "#E3B75A")


if __name__ == "__main__":
    lock = only_one()
    if lock:
        Clawd().root.mainloop()
