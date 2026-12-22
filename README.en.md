# Clawd Jetpack

[中文](README.md)

A pixel crab that lives on your Windows desktop. It jetpacks onto your windows, parachutes off them, and reacts to what your AI coding tools are doing.

![Demo](docs/demo.gif)

> **Unofficial fan project.** Not affiliated with or endorsed by Anthropic. The Clawd character belongs to Anthropic. See [NOTICE](NOTICE.md).

## Install

1. Download `clawd-jetpack-windows.zip` from [Releases](../../releases/latest) and unzip it.
2. Run `clawd-jetpack.exe`. Python is not required.
3. On first launch a panel lists your AI tools with the detected ones ticked. Click the orange button to connect them.

The app is unsigned, so Windows may show a warning. To run from source instead, install Python 3.11+ and double-click `clawd.pyw`. It has no third-party dependencies. The interface is in Chinese only for now.

## What it does

- **Drop it on a window**: it jetpacks to the top edge, rides along when the window moves, and parachutes off when the window closes.
- **Drop it in mid-air**: it parachutes down. **Fling it upward**: it launches.
- **Outfits and tricks**: 13 hats, 4 glasses, 6 accessories, and 28 tricks: guitar, breakdance, hula, backflips, figure skating, racing, fishing, magic, fireworks and more.
- **Agent status**: it types, hammers or writes while tools run, juggles for subagents or parallel sessions, waves when you need to approve something, and throws confetti or lifts a trophy when a turn finishes.

## Supported tools

Claude Code, Codex, Gemini CLI, Antigravity, Cursor, Kimi Code, ZCode and DeepSeek Harness.

The hook-based tools were tested with simulated events built from its official docs. Of these, only Claude Code has also been tried in a real session, which covered session start, thinking and session end. DeepSeek Harness was tested with the real 0.2.2-rc.5 command line against a mock model; its desktop window has not been checked yet. Reports from real use are welcome.

- Codex: approve the hooks with `/hooks` after connecting.
- Cursor: approval prompts are not detected.

## Privacy

Hooks receive event details from each tool but save only the state, time, tool name and folder name, in `~/.clawd`. Prompts, commands and replies are not saved. The app makes no network requests. Hooks only observe: they never approve, deny or change anything. Config files are backed up as `.clawd-backup` before each change.

## Credits and license

The idea of reacting to agent status comes from [clawd-on-desk](https://github.com/rullerzhou-afk/clawd-on-desk), which supports more tools and platforms. This project's code and drawings were written from scratch.

Code is under the [MIT License](LICENSE). The Clawd character is not covered. See [NOTICE](NOTICE.md).
