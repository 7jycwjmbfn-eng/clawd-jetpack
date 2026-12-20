"""接入、断开和事件识别的测试。全部在临时文件夹里进行，不碰真实配置。

运行：python -m unittest discover tests
测打包版：先 tools/build.ps1，再设环境变量 CLAWD_TEST_EXE=dist/clawd-jetpack/clawd-jetpack.exe
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from importlib.machinery import SourceFileLoader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = tempfile.mkdtemp(prefix="clawd test ")        # 故意带空格，模拟带空格的用户名
os.environ["CLAWD_TEST_USER"] = TEMP
os.environ["CLAWD_HOME"] = os.path.join(TEMP, ".clawd")
sys.path.insert(0, ROOT)
if os.environ.get("CLAWD_TEST_EXE"):
    sys.frozen, sys.executable = True, os.path.abspath(os.environ["CLAWD_TEST_EXE"])
import clawd_agents as agents  # noqa: E402

loader = SourceFileLoader("clawd", os.path.join(ROOT, "clawd.pyw"))
clawd = importlib.util.module_from_spec(importlib.util.spec_from_loader("clawd", loader))
loader.exec_module(clawd)

OTHER = [{"hooks": [{"type": "command", "command": "echo 别人的钩子"}]}]
CONFIGS = {
    "claude": {"theme": "dark"},
    "codex": {"hooks": {"Stop": OTHER}},
    "gemini": {"theme": "x", "hooks": {"AfterAgent": OTHER}},
    "antigravity": {"my-linter": {"Stop": [{"command": "x"}]}},
    "cursor": {"version": 1, "hooks": {"stop": [{"command": "y"}]}},
    "zcode": {"model": "glm", "hooks": {"enabled": True, "events": {"Stop": OTHER}}},
}
KIMI = '# 我的注释\ndefault_model = "k2"\n\n[[hooks]]\nevent = "Stop"\ncommand = "echo 别人的"\n'
# 各工具在 Windows 上启动钩子的方式
SHELL = {"claude": "bash", "codex": "powershell", "gemini": "powershell", "antigravity": "cmd", "cursor": "pipe",
         "kimi": "bash", "zcode": None}
BASH = shutil.which("bash", path=r"C:\Program Files\Git\bin") or "bash"


DSH = "# 我的注释\n- id: ui-chat\n  config:\n    transcriptView: standard\n"


def read(path):
    with open(path, "rb") as f:
        if path.endswith(".yml"):
            return f.read().decode("utf-8")
        return tomllib.load(f) if path.endswith(".toml") else json.loads(f.read())


def commands(tool):
    data = read(agents.TOOLS[tool]["path"])
    if tool == "kimi":
        return {h["event"]: h["command"] for h in data["hooks"] if agents.ours(h)}
    events = data["clawd"] if tool == "antigravity" else data["hooks"]["events"] if tool == "zcode" else data["hooks"]
    return {ev: [h["command"], *h["args"]] if "args" in h else h["command"]
            for ev, groups in events.items() for g in groups for h in g.get("hooks", [g]) if agents.ours(h)}


class Agents(unittest.TestCase):
    def setUp(self):
        for tool, data in CONFIGS.items():
            path = agents.TOOLS[tool]["path"]
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        path = agents.TOOLS["kimi"]["path"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(KIMI)
        for profile, text in (("desktop", DSH), ("web", "# 空的\n[]\n")):
            path = os.path.join(TEMP, ".dsh", "profiles", profile, "cordis.patch.yml")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        shutil.rmtree(clawd.SESSIONS, ignore_errors=True)

    def test_dsh_profiles(self):
        files = agents.dsh_files(agents.TOOLS["dsh"]["path"])
        self.assertEqual(len(files), 2)
        before = [read(f) for f in files]
        agents.connect("dsh", True)
        for f in files:
            self.assertEqual(read(f).count("- id: clawd\n"), 1)
            self.assertNotIn("[]", read(f))
        self.assertTrue(os.path.exists(agents.DSH_PLUGIN))
        agents.connect("dsh", False)
        self.assertEqual([read(f) for f in files], before)
        with self.assertRaises(ValueError):            # 和别人的插件写在同一条里，不动
            agents.dsh_text("- insert:\n    - id: a\n      name: x\n    - id: clawd\n      name: clawd_hook_dsh.mjs\n", False)

    @unittest.skipUnless(shutil.which("node"), "需要 node")
    def test_dsh_plugin(self):
        script = """
const fs = require('fs'), path = require('path'), { pathToFileURL } = require('url')
import(pathToFileURL(process.argv[2])).then(({ apply }) => {
  const on = {}, out = [], dir = path.join(process.env.CLAWD_HOME, 'sessions')
  apply({ on: (name, fn) => { on[name] = fn } })
  const s = { id: 'a1', header: { cwd: 'C:\\\\w\\\\项目' } }
  const kid = { id: 'k', header: { origin: 'subagent', parentSession: 'a1' } }
  const fire = (who, type, data = {}) => { on['session/event'](who, { type, data })
    out.push(fs.readdirSync(dir).map((f) => JSON.parse(fs.readFileSync(path.join(dir, f))).state || 'sub').sort().join('+')) }
  fire(s, 'turn/start'); fire(s, 'tool/call', { name: 'pwsh' }); fire(kid, 'turn/start'); fire(kid, 'approval/asked')
  fire(s, 'approval/decided'); fire(kid, 'turn/end', { reason: { kind: 'completed' } })
  fire(s, 'tool/call', { name: 'ask_user_question' }); fire(s, 'tool/result', { message: { isError: true } })
  fire(s, 'turn/end', { reason: { kind: 'aborted' } }); fire(s, 'turn/end', { reason: { kind: 'completed' } })
  fire(s, 'step/start'); on['session/event'](null, null); on['session/disposed'](s)
  console.log(out.join(' ') + ' left=' + fs.readdirSync(dir).length)
})"""
        path = os.path.join(TEMP, "check.cjs")
        with open(path, "w", encoding="utf-8") as f:
            f.write(script)
        r = subprocess.run([shutil.which("node"), path, os.path.join(ROOT, "clawd_hook_dsh.mjs")], capture_output=True, text=True,
                           encoding="utf-8")
        self.assertEqual(r.stdout.strip(), "think work sub+work alert+sub sub+work work alert error idle done done left=0",
                         r.stderr)

    def test_round_trip(self):
        for tool, info in agents.TOOLS.items():
            with self.subTest(tool):
                before = read(info["path"])
                agents.connect(tool, True)
                once = read(info["path"])
                agents.connect(tool, True)
                self.assertEqual(read(info["path"]), once)
                self.assertTrue(agents.connected(tool))
                agents.connect(tool, False)
                self.assertEqual(read(info["path"]), before)
                self.assertFalse(agents.connected(tool))
        with open(agents.TOOLS["kimi"]["path"], encoding="utf-8") as f:
            self.assertEqual(f.read(), KIMI)

    def test_broken_config_untouched(self):
        path = agents.TOOLS["gemini"]["path"]
        with open(path, "w") as f:
            f.write("{ // comment\n")
        with self.assertRaises(ValueError):
            agents.connect("gemini", True)
        with open(path) as f:
            self.assertEqual(f.read(), "{ // comment\n")

    def fire(self, tool, event, payload):
        cmd = commands(tool)[event]
        args = {"bash": [BASH, "-c", cmd], "powershell": ["powershell", "-NoProfile", "-Command", cmd],
                "pipe": ["powershell", "-NoProfile", "-Command", f"$input | {cmd}"],
                "cmd": f'cmd /d /s /c "{cmd}"', None: cmd}[SHELL[tool]]
        if not agents.WINDOWS and SHELL[tool]:
            args = ["/bin/sh", "-c", cmd]
        r = subprocess.run(args, input=json.dumps(payload, ensure_ascii=False).encode(), capture_output=True)
        self.assertEqual((r.returncode, r.stderr), (0, b""), (tool, event))
        self.assertEqual(r.stdout.strip(), b"{}" if tool in ("gemini", "antigravity", "cursor") else b"")
        return clawd.read_agents()[0]

    def test_events(self):
        base = {"session_id": "s1", "cwd": "C:\\w\\项目", "prompt": "修好这个“测试”吧"}
        agy = {"conversationId": "k1", "rootConversationId": "k1", "workspacePaths": ["C:\\w\\项目"], "cwd": ""}
        cur = {"conversation_id": "q1", "workspace_roots": ["C:\\w\\demo"], "prompt": "改一下这里"}
        call = {"toolCall": {"name": "run_command", "args": {}}}
        flows = {
            "claude": [("UserPromptSubmit", base, "think"), ("PreToolUse", {**base, "tool_name": "Bash"}, "work"),
                       ("PreToolUse", {**base, "tool_name": "AskUserQuestion"}, "alert"),
                       ("PreToolUse", {**base, "tool_name": "Bash"}, "work"),
                       ("SubagentStart", {**base, "agent_id": "z"}, "juggle"),
                       ("SubagentStop", {**base, "agent_id": "z"}, "work"), ("PreCompact", base, "sweep"),
                       ("PostCompact", base, None), ("Stop", base, "done"), ("SessionEnd", base, None)],
            "codex": [("UserPromptSubmit", base, "think"), ("PermissionRequest", base, "alert"),
                      ("PostToolUse", base, "work"), ("Interrupt", base, None), ("Stop", base, "done")],
            "gemini": [("BeforeAgent", base, "think"), ("BeforeTool", base, "work"), ("Notification", base, "alert"),
                       ("AfterAgent", base, "done")],
            "antigravity": [("PreInvocation", agy, "think"), ("PreToolUse", {**agy, **call}, "work"),
                            ("PostToolUse", {**agy, **call, "error": "x"}, "error"),
                            ("PostToolUse", {**agy, **call}, "work"),
                            ("Stop", {**agy, "conversationId": "child", "fullyIdle": True}, "work"),
                            ("Stop", {**agy, "fullyIdle": False}, "work"), ("Stop", {**agy, "fullyIdle": True}, "done")],
            "cursor": [("beforeSubmitPrompt", cur, "think"), ("postToolUse", cur, "work"),
                       ("stop", {**cur, "status": "aborted"}, None), ("stop", {**cur, "status": "completed"}, "done")],
            "kimi": [("UserPromptSubmit", base, "think"), ("PermissionRequest", base, "alert"),
                     ("PermissionResult", base, "work"), ("StopFailure", base, "error"), ("Stop", base, "done")],
            "zcode": [("UserPromptSubmit", base, "think"), ("PreToolUse", base, "work"),
                      ("PostToolUseFailure", base, "error"), ("Stop", base, "done")],
        }
        for tool, steps in flows.items():
            agents.connect(tool, True)
            shutil.rmtree(clawd.SESSIONS, ignore_errors=True)
            for event, payload, want in steps:
                with self.subTest(tool=tool, event=event):
                    self.assertEqual(self.fire(tool, event, payload), want)
            for f in os.listdir(clawd.SESSIONS):          # 提示词不能落盘
                with open(os.path.join(clawd.SESSIONS, f), encoding="utf-8") as fh:
                    self.assertNotIn("prompt", fh.read())


def tearDownModule():
    shutil.rmtree(TEMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
