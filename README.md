# Clawd Jetpack

[English](README.en.md)

一只住在 Windows 桌面上的像素小螃蟹。它会背火箭跳上你的窗口、撑伞跳下来，还知道你的 AI 编程工具在忙什么。

![动作演示](docs/demo.gif)

> **非官方粉丝作品**，与 Anthropic 无关，也未获其认可。Clawd 形象归 Anthropic 所有，详见 [NOTICE](NOTICE.md)。

## 安装

1. 到 [Releases](../../releases/latest) 下载 `clawd-jetpack-windows.zip` 并解压。
2. 双击 `clawd-jetpack.exe`，不用装 Python。
3. 第一次打开会弹出面板，检测到的 AI 工具已经勾好，点"一键接上"。

程序没有数字签名，Windows 可能会弹出安全提示。不放心的话，可以直接用源码运行：装好 Python 3.11 以上，双击 `clawd.pyw`，不需要任何第三方库。

## 它会什么

- **拖到窗口上松手**：点火，跳到那个窗口的顶边。窗口移动它跟着走，窗口关了它就跳伞。
- **在空中松手**：撑开降落伞飘下来。**往上甩一把**：直接发射。
- **换装**：13 种帽子、4 种眼镜、6 种配饰、8 套套装。
- **表演**：28 种，有跳舞、街舞、草裙舞、弹吉他、后空翻、玩滑板、花样滑冰、开赛车、钓鱼、变魔术、堆雪人、放烟花等。戴不同的帽子，爱做的表演也不同。
- **不打扰**：全屏时自动隐藏；可以让它待在原地，或者不主动说话。

![换装和表演](docs/wardrobe.png)

![全部动作](docs/tricks.gif)

## 支持的 AI 工具

| 工具 | 接上后要做什么 | 验证情况 |
|---|---|---|
| Claude Code | 新开会话 | 真实会话里收到了开始、思考、结束；其余为模拟事件 |
| Codex | 用 `/hooks` 点信任 | 模拟事件 |
| Gemini CLI | 重启 | 模拟事件 |
| Antigravity | 重启 | 模拟事件 |
| Cursor | 重启 | 模拟事件；看不到"等你批准" |
| Kimi Code | 不用 | 模拟事件 |
| ZCode（智谱 GLM） | 重启 | 模拟事件 |
| DeepSeek Harness | 重启 | 真软件（0.2.2-rc.5 命令行）加模拟模型，全流程通过；桌面版界面待验证 |

- 在 Claude Code 里使用 GLM、DeepSeek、Kimi 等模型，接上 Claude Code 就能识别。
- DeepSeek Harness 不走钩子，用的是一个小插件 [clawd_hook_dsh.mjs](clawd_hook_dsh.mjs)。会接上桌面版、网页版等 profile（一次性的 headless 任务除外），不需要联网装包。
- "模拟事件"是指按官方文档的格式测过，还没在真软件里跑。欢迎试用后提 issue 告诉我们结果。

| 状态 | 反应 |
|---|---|
| 思考 | 思考泡泡、沙漏或灯泡 |
| 调用工具 | 敲笔记本、打铁或写字 |
| 子代理，或多个会话同时在跑 | 抛球 |
| 等你批准 | 举钳子，冒感叹号 |
| 报错 | 冒烟 |
| 完成 | 撒彩纸，或举奖杯 |
| 压缩上下文 | 扫地 |

**手动接入**：右键 → 连接 AI 工具，可以逐个勾选或断开。没检测到的，在面板里手动指定配置文件夹。

**其他工具**：任何能执行命令的工具都可以上报状态。源码版用 `python ~/.clawd/clawd_hook.py`，打包版用 `~/.clawd/hook/clawd_hook.exe`（先接上任意一个工具，这个文件才会出现）：

```
echo {"session_id":"1","cwd":"C:/my/project"} | python clawd_hook.py mytool Stop
```

事件名见 [clawd_hook.py](clawd_hook.py) 里的 `STATES`。

## 隐私和安全

- 钩子会从工具那里收到事件详情，但只保存状态、时间、工具名和文件夹名，存在 `~/.clawd`。提示词、命令和回复都不保存。
- 不联网，没有统计。
- 钩子只旁观，不会批准、拒绝或修改任何操作。
- 改配置前会在旁边备份一份 `.clawd-backup`；读不懂的配置文件一律不动。

**卸载**：右键 → 连接 AI 工具 → 全部断开，再关掉"开机自动启动"，然后删掉程序文件夹和 `~/.clawd`。

## 已知局限

- 只支持 Windows，只在主屏活动，界面目前只有中文。
- 最大化的窗口顶边贴着屏幕，站不下。
- 批准之后，感叹号可能还会留一会儿，最多 1 分钟。
- 中途打断 Claude Code 时，它可能还会接着忙一阵，最长 30 分钟。

## 参与

- **加帽子、台词**：改 [clawd_wardrobe.py](clawd_wardrobe.py)，一顶帽子就是几行色块。
- **加表演**：在 [clawd_tricks.py](clawd_tricks.py) 里写一个函数，再到 `TRICKS` 里登记；`python tools/make_tricks.py` 可以预览。
- **加工具**：在 [clawd_agents.py](clawd_agents.py) 的 `TOOLS` 里加一项。
- **测试**：`python -m unittest discover tests`，只用临时文件夹，不碰真实配置。
- **打包**：`tools/build.ps1`。

## 致谢和协议

状态联动的思路参考了 [clawd-on-desk](https://github.com/rullerzhou-afk/clawd-on-desk)，它支持更多工具和系统，也值得一试。本项目的代码和画面都是重新写的，没有使用它的代码或素材。

代码使用 [MIT 协议](LICENSE)，不包含 Clawd 形象，见 [NOTICE](NOTICE.md)。
