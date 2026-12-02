// 从 public/app.js 逐字派生 Vue 侧的视图/交互引擎。
// 唯一改造：剥掉 IIFE 外壳、包成 bootEngine()、末尾暴露状态桥接接口。
// 任何模板字符串都不允许手工改写，否则 1:1 视觉无法保证。
//
// 取源优先级：
//   1) Git HEAD 中的 frontend/public/app.js —— 用户的原型提交版本，视觉唯一基准；
//   2) 工作区 public/app.js —— 仅在 Git 不可用时兜底。
// 之所以锚定 HEAD：其他功能会以补丁方式往工作区的 app.js 注入接线代码，
// 那些注入不属于原型视图，不能混进引擎。
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { execFileSync } from 'node:child_process'

const root = process.cwd()
const repoRoot = path.resolve(root, '..')
const srcPath = path.join(root, 'public/app.js')
const outPath = path.join(root, 'src/engine/prototype.js')

let raw
let srcLabel
try {
  raw = execFileSync('git', ['-C', repoRoot, 'show', 'HEAD:frontend/public/app.js'], {
    maxBuffer: 64 * 1024 * 1024,
  })
  srcLabel = 'git HEAD:frontend/public/app.js'
} catch {
  raw = fs.readFileSync(srcPath)
  srcLabel = 'worktree public/app.js'
}

const srcSha = crypto.createHash('sha256').update(raw).digest('hex')
const src = raw.toString('utf8')
const lines = src.split(/\r?\n/)

const startIdx = lines.findIndex(l => l.trim() === "(()=>{'use strict';")
const endIdx = lines.findIndex(l => l.trim() === '})();')
if (startIdx < 0 || endIdx < 0 || endIdx <= startIdx) {
  throw new Error(`无法定位 ${srcLabel} 的 IIFE 边界，拒绝派生`)
}

// 保留 IIFE 之前（字体库/面板）、IIFE 内部全部、IIFE 之后（在线字体）
const body = [
  ...lines.slice(0, startIdx),
  ...lines.slice(startIdx + 1, endIdx),
  ...lines.slice(endIdx + 1),
].join('\n')

const bridge = `
// ===== Vue <-> 引擎 状态桥接（派生追加，勿删） =====
window.__ZX_ENGINE__ = {
  render,
  zxApi,
  zxSaveSession,
  zxClearSession,
  zxBootstrapAuth,
  getState: () => ({ page, song, playing, playerOpen, zxUser, search, liked: [...liked] }),
  setUser: (u) => { zxUser = u; render(); },
};
`

const out = `/* 由 scripts/derive-engine.mjs 从 ${srcLabel} 派生，禁止手工编辑。
 * 源 SHA256: ${srcSha}
 * 视图 DOM 与交互逻辑与原型逐字一致；Vue 层负责路由元信息、状态与 API。 */
export function bootEngine() {
'use strict';
${body}
${bridge}
}
`

fs.mkdirSync(path.dirname(outPath), { recursive: true })
fs.writeFileSync(outPath, out)
console.log('DERIVED', outPath, 'from', srcLabel, 'srcSha', srcSha.slice(0, 12))
