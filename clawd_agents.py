"""把 Clawd 接到各家 AI 编程工具上：检测装没装、加钩子、去掉钩子。

规矩：只增删自己的条目；读不懂的配置文件一律不动；每次改动前留一份 .clawd-backup。
要支持新工具，在 TOOLS 里加一项即可。
"""
import ctypes
import json
import os
import re
import shlex
import shutil
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
USER = os.environ.get("CLAWD_TEST_USER") or os.path.expanduser("~")
HOME = os.environ.get("CLAWD_HOME") or os.path.join(USER, ".clawd")
MARK = "clawd_hook"                     # 靠命令里的这个名字认出自己的条目
WINDOWS = sys.platform == "win32"
FROZEN = getattr(sys, "frozen", False)  # 打包成 exe 后运行
HOOK = os.path.join(HOME, "hook") if FROZEN else os.path.join(HOME, "clawd_hook.py")
DSH_PLUGIN = os.path.join(HOME, "clawd_hook_dsh.mjs")
PLACES = os.path.join(HOME, "places.json")   # 用户手动指定的配置位置
BEGIN, END = "# >>> clawd 桌宠，自动生成 >>>", "# <<< clawd 桌宠 <<<"


def at(*parts, env=None):
    """用户目录下的路径；工具支持用环境变量改位置时优先用它。"""
    base = None if os.environ.get("CLAWD_TEST_USER") else os.environ.get(env or "")
    return os.path.join(base, *parts[1:]) if base else os.path.join(USER, *parts)


def plain(path):
    """Windows 的命令里不加引号，所以路径不能有空格；有的话换成短路径。"""
    if not WINDOWS:
        return path                      # 由 command() 按 shell 规则加引号
    if " " in path:
        folder, name = os.path.split(path)   # 文件名要原样留着，靠它认出自己的条目
        buf = ctypes.create_unicode_buffer(1024)
        ctypes.windll.kernel32.GetShortPathNameW(folder, buf, 1024)
        path = os.path.join(buf.value or folder, name)
    if re.search(r"[\s&()'^%$;]", path):
        raise ValueError("路径里有特殊字符")
    return path.replace("\\", "/")


def python(windowed):
    """windowed：用不弹黑框的 pythonw。经 cmd 或 PowerShell 启动时必须用 python，它们不会等 pythonw。"""
    folder, name = os.path.split(sys.executable)
    want = os.path.join(folder, "pythonw.exe" if windowed else "python.exe")
    return plain(want if os.path.exists(want) else sys.executable)


def argv(tool, event, windowed=False):
    if FROZEN and not WINDOWS:
        return [os.path.join(HOOK, "clawd_hook"), tool, event]
    if FROZEN:
        return [plain(os.path.join(HOOK, "clawd_hookw.exe" if windowed else "clawd_hook.exe")), tool, event]
    return [python(windowed), plain(HOOK), tool, event]


def command(tool, event, windowed=False):
    parts = argv(tool, event, windowed)
    return " ".join(parts) if WINDOWS else shlex.join(parts)


def install_hook():
    """把钩子程序放到用户目录，桌宠挪了位置或删掉也不会让工具报错。"""
    os.makedirs(HOME, exist_ok=True)
    if FROZEN and WINDOWS:
        shutil.copytree(os.path.join(os.path.dirname(sys.executable), "hook"), HOOK, dirs_exist_ok=True)
    elif FROZEN:                         # Mac 上不能原地覆盖已签名的程序，整个文件夹换掉
        new, old = HOOK + ".new", HOOK + ".old"
        shutil.rmtree(new, ignore_errors=True)
        shutil.rmtree(old, ignore_errors=True)
        contents = os.path.dirname(os.path.dirname(sys.executable))
        shutil.copytree(os.path.join(contents, "Resources", "hook"), new, symlinks=True)
        if os.path.exists(HOOK):
            os.rename(HOOK, old)
        os.rename(new, HOOK)
        shutil.rmtree(old, ignore_errors=True)
    else:
        shutil.copyfile(os.path.join(HERE, "clawd_hook.py"), HOOK)
    shutil.copyfile(os.path.join(HERE, "clawd_hook_dsh.mjs"), DSH_PLUGIN)


# ---------- 读写配置 ----------
def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("配置格式不认识")
    return data


def store(path, text):
    path = os.path.realpath(path)        # 配置是软链接时改真正的文件
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copyfile(path, path + ".clawd-backup")
    tmp = path + ".clawd-tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def store_json(path, data):
    store(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def ours(entry):
    return MARK in json.dumps(entry)


def strip(events):
    """从 {事件: [条目]} 里去掉自己的条目，空了的事件也去掉。"""
    for ev in list(events):
        if isinstance(events[ev], list) and any(ours(g) for g in events[ev]):
            events[ev] = [g for g in events[ev] if not ours(g)]
            if not events[ev]:
                del events[ev]


# ---------- 各家的写法 ----------
def grouped(tool, events, entry):
    """Claude Code 那种 {"hooks": {事件: [{"hooks": [...]}]}}，Codex 和 Gemini 同款。"""
    def edit(path, on):
        data = load(path)
        hooks = data.setdefault("hooks", {})
        strip(hooks)
        for ev in events if on else ():
            hooks.setdefault(ev, []).append({"hooks": [entry(tool, ev)]})
        if not hooks:
            del data["hooks"]
        store_json(path, data)
    return edit


def claude_entry(tool, ev):
    h = {"type": "command", "command": command(tool, ev, windowed=True), "timeout": 5}
    return h if ev == "SessionEnd" else {**h, "async": True}


def codex_entry(tool, ev):
    h = {"type": "command", "command": command(tool, ev), "timeout": 3}
    return h if ev in ("SessionEnd", "Interrupt") else {**h, "async": True}


def gemini_entry(tool, ev):
    return {"type": "command", "name": "clawd", "command": command(tool, ev), "timeout": 5000}


def edit_zcode(path, on):
    data = load(path)
    hooks = data.setdefault("hooks", {})
    events = hooks.setdefault("events", {})
    strip(events)
    if on:
        hooks.setdefault("enabled", True)
        for ev in TOOLS["zcode"]["events"]:
            exe, *args = argv("zcode", ev, windowed=True)
            events.setdefault(ev, []).append({"hooks": [{"type": "process", "command": exe, "args": args,
                                                        "timeoutMs": 5000}]})
    elif not events:
        del hooks["events"]
        if hooks in ({}, {"enabled": True}):
            del data["hooks"]
    store_json(path, data)


def edit_cursor(path, on):
    data = load(path)
    data.setdefault("version", 1)
    hooks = data.setdefault("hooks", {})
    strip(hooks)
    for ev in TOOLS["cursor"]["events"] if on else ():
        hooks.setdefault(ev, []).append({"command": command("cursor", ev), "timeout": 5})
    store_json(path, data)


def edit_antigravity(path, on):
    data = load(path)
    data.pop("clawd", None)
    if on:
        mine = data["clawd"] = {}
        for ev in TOOLS["antigravity"]["events"]:
            h = {"type": "command", "command": command("antigravity", ev), "timeout": 5}
            mine[ev] = [{"matcher": "*", "hooks": [h]}] if "ToolUse" in ev else [h]
    store_json(path, data)


def edit_kimi(path, on):
    """TOML 只在末尾加一段带标记的内容，其余原样保留；改完先验证能读，再落盘。"""
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            text = f.read().replace("\r\n", "\n")
    before = tomllib.loads(text)
    text = re.sub(rf"\n?{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "", text, flags=re.S)
    rest = tomllib.loads(text)
    if on:
        rows = [f'[[hooks]]\nevent = "{ev}"\ncommand = "{command("kimi", ev)}"\ntimeout = 5\n'
                for ev in TOOLS["kimi"]["events"]]
        text = (text.rstrip("\n") + "\n" if text else "") + "\n" + BEGIN + "\n" + "\n".join(rows) + END + "\n"
    after = tomllib.loads(text)
    keep = lambda d: {**d, "hooks": [h for h in d.get("hooks", []) if not ours(h)]}
    if not keep(before) == keep(rest) == keep(after):
        raise ValueError("改动会影响其他设置")
    store(path, text)


def dsh_files(path):
    """DeepSeek Harness 的每个 profile（桌面版、网页版等）各有一份补丁文件，都要接。"""
    root = os.path.dirname(os.path.dirname(path))
    files = [path] if os.path.exists(path) else []
    if os.path.basename(root) == "profiles" and os.path.isdir(root):
        files = [f for d in sorted(os.listdir(root)) if d != "headless"
                 and os.path.exists(f := os.path.join(root, d, "cordis.patch.yml"))]
    return files


def dsh_text(text, on):
    """YAML 补丁文件是一个列表。按顶格的 "- " 切成条目，只增删自己那一条。"""
    parts = re.split(r"(?m)^(?=- )", text)
    mine = [p for p in parts if MARK in p]
    if any(len(re.findall(r"(?m)^\s+(?:- )?name:", p)) != 1 for p in mine):
        raise ValueError("和别的插件混在同一条里了")
    text = "".join(p for p in parts if MARK not in p)
    empty = not re.sub(r"(?m)^\s*#.*$", "", text).replace("[]", "").strip()
    if on:
        if not empty and not re.search(r"(?m)^- ", text):
            raise ValueError("配置格式不认识")
        if empty:
            text = re.sub(r"(?m)^\[\]\s*$", "", text)
        text = text.rstrip("\n") + "\n" if text.strip() else ""
        place = DSH_PLUGIN.replace("\\", "/").replace("'", "''")
        return text + f"- insert:\n    - id: clawd\n      name: '{place}'\n"
    if mine and empty:
        text = text.rstrip("\n") + "\n[]\n" if text.strip() else "[]\n"
    return text


def edit_dsh(path, on):
    files = dsh_files(path)
    if not files:
        raise FileNotFoundError("没找到 profile")
    new = []
    for f in files:                      # 全部算好再写，避免改一半
        with open(f, encoding="utf-8-sig", newline="") as fh:
            new.append((f, dsh_text(fh.read().replace("\r\n", "\n"), on)))
    for f, text in new:
        store(f, text)


CLAUDE_EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
                 "PermissionRequest", "PreCompact", "PostCompact", "Stop", "SubagentStart", "SubagentStop", "SessionEnd"]
CODEX_EVENTS = [e for e in CLAUDE_EVENTS if e != "PostToolUseFailure"] + ["Interrupt"]
GEMINI_EVENTS = ["SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "Notification", "PreCompress",
                 "AfterAgent", "SessionEnd"]

# name 显示名；path 配置文件；found 这些路径有一个存在就算装了；note 接上后要用户做的事
TOOLS = {
    "claude": {
        "name": "Claude Code", "path": at(".claude", "settings.json", env="CLAUDE_CONFIG_DIR"),
        "found": [at(".claude")], "events": CLAUDE_EVENTS,
        "edit": grouped("claude", CLAUDE_EVENTS, claude_entry), "note": "新开的会话生效"},
    "codex": {
        "name": "Codex", "path": at(".codex", "hooks.json", env="CODEX_HOME"),
        "found": [at(".codex", env="CODEX_HOME")], "events": CODEX_EVENTS,
        "edit": grouped("codex", CODEX_EVENTS, codex_entry), "note": "还要在 Codex 里用 /hooks 点信任"},
    "gemini": {
        "name": "Gemini CLI", "path": at(".gemini", "settings.json"),
        "found": [at(".gemini", "settings.json")], "events": GEMINI_EVENTS,
        "edit": grouped("gemini", GEMINI_EVENTS, gemini_entry), "note": "重启 Gemini CLI 生效"},
    "antigravity": {
        "name": "Antigravity", "path": at(".gemini", "config", "hooks.json"),
        "found": [at(".gemini", d) for d in ("antigravity", "antigravity-ide", "antigravity-cli")],
        "events": ["SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"],
        "edit": edit_antigravity, "note": "重启 Antigravity 生效"},
    "cursor": {
        # 不挂 preToolUse：它是权限钩子，返回稍有不对就会拦下操作，不值得冒险
        "name": "Cursor", "path": at(".cursor", "hooks.json"), "found": [at(".cursor")],
        "events": ["sessionStart", "beforeSubmitPrompt", "postToolUse", "postToolUseFailure", "preCompact",
                   "stop", "sessionEnd"],
        "edit": edit_cursor, "note": "重启 Cursor 生效"},
    "kimi": {
        "name": "Kimi Code", "path": at(".kimi-code", "config.toml", env="KIMI_CODE_HOME"),
        "found": [at(".kimi-code", env="KIMI_CODE_HOME")],
        "events": CLAUDE_EVENTS + ["PermissionResult", "StopFailure", "Interrupt"],
        "edit": edit_kimi, "note": "马上生效"},
    "zcode": {
        "name": "ZCode（智谱 GLM）", "path": at(".zcode", "cli", "config.json"), "found": [at(".zcode")],
        "events": ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
                   "PermissionRequest", "Stop"],
        "edit": edit_zcode, "note": "重启 ZCode 生效"},
    "dsh": {
        "name": "DeepSeek Harness", "path": at(".dsh", "profiles", "desktop", "cordis.patch.yml", env="DSH_HOME"),
        "found": [at(".dsh", "profiles", env="DSH_HOME")], "events": [],
        "edit": edit_dsh, "files": dsh_files, "note": "重启 DeepSeek Harness 生效"},
}


def set_place(tool, folder):
    """手动指定某个工具的配置文件夹，并记住。"""
    TOOLS[tool]["path"] = os.path.join(folder, os.path.basename(TOOLS[tool]["path"]))
    TOOLS[tool]["found"] = [folder]
    try:
        places = load(PLACES)
    except ValueError:
        places = {}
    places[tool] = folder
    os.makedirs(HOME, exist_ok=True)
    with open(PLACES, "w", encoding="utf-8") as f:
        json.dump(places, f, ensure_ascii=False)


def restore_places():
    try:
        for tool, folder in load(PLACES).items():
            if tool in TOOLS and os.path.isdir(folder):
                set_place(tool, folder)
    except (OSError, ValueError, TypeError):
        pass


def installed(tool):
    return any(os.path.exists(p) for p in TOOLS[tool]["found"])


def connected(tool):
    files = TOOLS[tool].get("files", lambda path: [path])
    for path in files(TOOLS[tool]["path"]):
        try:
            with open(path, encoding="utf-8-sig") as f:
                if MARK in f.read():
                    return True
        except (OSError, ValueError):
            pass
    return False


def connect(tool, on):
    """接上或断开一个工具。出错就抛异常，原配置保持不变。"""
    if on:
        install_hook()
    elif not connected(tool):
        return
    TOOLS[tool]["edit"](TOOLS[tool]["path"], on)


def refresh_hook():
    """桌宠升级后，把已安装的钩子脚本也换成新的。"""
    try:
        if os.path.exists(HOOK):
            install_hook()
    except OSError:          # 正好有钩子在运行，下次再换
        pass


def tool_name(code):
    return TOOLS[code]["name"].split("（")[0] if code in TOOLS else code


restore_places()
