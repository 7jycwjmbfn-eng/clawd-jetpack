// DeepSeek Harness 插件：把会话状态写成小文件给 Clawd 看。
// 只旁观：不注册工具、不回答审批、不改任何事件。只记录状态、时间和文件夹名，不记录对话内容。
// 写法与 clawd_hook.py 一致；任何错误都吞掉，不影响 DeepSeek Harness。
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const DIR = path.join(process.env.CLAWD_HOME || path.join(os.homedir(), '.clawd'), 'sessions')
const clean = (v) => String(v).replace(/[^\w-]/g, '').slice(0, 80)

export const name = 'clawd'

function write(file, data) {
  fs.mkdirSync(DIR, { recursive: true })
  const tmp = `${file}.${process.pid}.tmp`
  fs.writeFileSync(tmp, JSON.stringify(data))
  for (let i = 0; i < 3; i++) {
    try { return fs.renameSync(tmp, file) } catch { /* 桌宠可能正好在读 */ }
  }
  fs.rmSync(tmp, { force: true })
}

// 返回 Clawd 的状态；undefined 表示这个事件不用管
function stateOf({ type, data }) {
  switch (type) {
    case 'turn/start': return 'think'
    case 'tool/call': return data.name === 'ask_user_question' ? 'alert' : 'work'
    case 'tool/result': return data.message?.isError ? 'error' : 'work'
    case 'approval/asked': return 'alert'
    case 'approval/decided': return 'work'
    case 'compaction/start': return 'sweep'
    case 'compaction/end': return 'think'
    case 'turn/end': {
      const kind = data.reason?.kind
      return kind === 'completed' || kind === 'max-tokens' ? 'done' : kind === 'error' ? 'fail' : 'idle'
    }
  }
}

export function apply(ctx) {
  const guard = (fn) => (...args) => { try { fn(...args) } catch { /* 宁可不显示，也不打扰 */ } }
  const main = (id) => path.join(DIR, `dsh-${clean(id)}.json`)
  const sub = (s) => path.join(DIR, `dsh-${clean(s.header.parentSession)}.${clean(s.id)}.sub`)
  const isSub = (s) => s.header?.origin === 'subagent' && s.header.parentSession

  ctx.on('session/event', guard((session, event) => {
    const state = stateOf(event)
    if (!state) return
    const ts = Date.now() / 1000
    let id = session.id
    if (isSub(session)) {
      if (event.type === 'turn/start') return write(sub(session), { ts })
      if (event.type === 'turn/end') return fs.rmSync(sub(session), { force: true })
      if (state !== 'alert' && event.type !== 'approval/decided') return
      id = session.header.parentSession      // 子代理等批准时，也算主会话在等
    }
    const cwd = String(session.header?.cwd || '').replace(/\\/g, '/').replace(/\/+$/, '')
    write(main(id), { state, ts, tool: 'dsh', name: cwd.split('/').pop() })
  }), { global: true })

  ctx.on('session/disposed', guard((session) => {
    fs.rmSync(isSub(session) ? sub(session) : main(session.id), { force: true })
  }), { global: true })
}
