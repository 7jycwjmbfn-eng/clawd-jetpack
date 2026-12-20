"""各家 AI 编程工具共用的钩子：把会话状态写成小文件给 Clawd 看。

用法：python clawd_hook.py <工具代号> <事件名>，事件详情从标准输入读 JSON。
自己的脚本也能用：  echo {"session_id":"1","cwd":"C:/my/proj"} | python clawd_hook.py mytool Stop

只记录状态、时间、工具代号和文件夹名，不记录提示词、命令或回复内容。
任何错误都静默退出，永远不拦截、不修改工具的操作。
"""
import json
import os
import re
import sys
import time

HOME = os.environ.get("CLAWD_HOME") or os.path.join(os.path.expanduser("~"), ".clawd")
DIR = os.path.join(HOME, "sessions")
# 事件名统一转小写后对照；同一行是各家对同一件事的不同叫法
STATES = {
    "sessionstart": "idle", "interrupt": "idle", "postcompact": "idle",
    "userpromptsubmit": "think", "beforesubmitprompt": "think", "beforeagent": "think", "preinvocation": "think",
    "pretooluse": "work", "posttooluse": "work", "beforetool": "work", "aftertool": "work", "permissionresult": "work",
    "posttoolusefailure": "error", "stopfailure": "fail",
    "permissionrequest": "alert", "notification": "alert",
    "precompact": "sweep", "precompress": "sweep",
    "stop": "done", "afteragent": "done",
}
ASK_TOOLS = {"askuserquestion", "exitplanmode", "ask_question", "ask_user", "request_user_input"}


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def write(path, data):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    for _ in range(20):          # 桌宠可能正好在读这个文件
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(0.01)
    remove(tmp)


def parse(raw):
    """正常读 JSON；被 PowerShell 弄坏编码时，只把用得到的几个字段抠出来。"""
    text = raw.decode("utf-8-sig", "replace")
    try:
        e = json.loads(text)
        return e if isinstance(e, dict) else {}
    except ValueError:
        keys = ("session_id", "conversation_id", "cwd", "status", "tool_name", "agent_id", "subagent_id")
        found = ((k, re.search(rf'"{k}"\s*:\s*("(?:[^"\\]|\\.)*")', text)) for k in keys)
        out = {}
        for k, m in found:
            if m:
                try:
                    out[k] = json.loads(m.group(1))
                except ValueError:
                    pass
        root = re.search(r'"workspace_roots"\s*:\s*\[\s*("(?:[^"\\]|\\.)*")', text)
        if root:
            out["workspace_roots"] = [json.loads(root.group(1))]
        return out


def clean(v):
    return re.sub(r"[^\w-]", "", str(v))[:80]


def record(tool, event, e):
    now = time.time()
    event = (event or e.get("hook_event_name") or e.get("hookEventName") or "").lower()
    own = e.get("session_id") or e.get("conversation_id") or e.get("conversationId")
    root = e.get("rootConversationId") or own
    if not root:
        return
    sid = f"{tool}-{clean(root)}"
    if root != own and event == "stop":
        return                   # Antigravity 的子代理结束，不算整轮结束
    os.makedirs(DIR, exist_ok=True)
    if event in ("subagentstart", "subagentstop"):
        who = clean(e.get("agent_id") or e.get("subagent_id") or e.get("agent_name") or "x")
        sub = os.path.join(DIR, f"{sid}.{who}.sub")
        return write(sub, {"ts": now}) if event == "subagentstart" else remove(sub)
    if event == "sessionend":
        for f in os.listdir(DIR):
            if f.startswith(sid + "."):
                remove(os.path.join(DIR, f))
        return
    state = STATES.get(event)
    if not state:
        return
    call = e.get("toolCall") if isinstance(e.get("toolCall"), dict) else {}
    name = str(e.get("tool_name") or call.get("name") or "").lower()
    if event in ("pretooluse", "beforetool") and name in ASK_TOOLS:
        state = "alert"
    elif event == "posttooluse" and call and e.get("error"):
        state = "error"          # Antigravity 没有单独的失败事件
    elif event == "stop":
        why = e.get("status") or e.get("terminationReason")
        if why in ("aborted", "USER_CANCELED"):
            state = "idle"
        elif why in ("error", "ERROR"):
            state = "fail"
        elif e.get("fullyIdle") is False:
            state = "work"       # 后台任务还在跑
    folders = e.get("workspace_roots") or e.get("workspacePaths") or [""]
    cwd = str(e.get("cwd") or folders[0]).replace("\\", "/").rstrip("/")
    write(os.path.join(DIR, sid + ".json"),
          {"state": state, "ts": now, "tool": tool, "name": cwd.rsplit("/", 1)[-1]})


if __name__ == "__main__":
    try:
        args = sys.argv[1:] + ["", ""]
        record(clean(args[0]) or "other", args[1], parse(sys.stdin.buffer.read()))
    except Exception:
        pass
    try:                         # 空对象表示“没意见，照常进行”，部分工具要求必须有输出
        if sys.argv[1] in ("gemini", "antigravity", "cursor"):
            sys.stdout.write("{}")
            sys.stdout.flush()
    except Exception:
        pass
