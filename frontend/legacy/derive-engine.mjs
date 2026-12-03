// 从 public/app.js 逐字派生 Vue 侧的视图/交互引擎。
// 改造：剥掉 IIFE 外壳、包成 bootEngine()、末尾暴露状态桥接接口；
//       并在派生期幂等注入「未登录门禁」视图修复（见 AUTH_GATE 段）。
// 任何模板字符串都不允许手工改写，否则 1:1 视觉无法保证。
//
// 取源优先级：
//   1) Git HEAD 中的 frontend/public/app.js —— 用户的原型提交版本，视觉唯一基准；
//   2) 工作区 public/app.js —— 仅在 Git 不可用时兜底。
// 之所以锚定 HEAD：其他功能会以补丁方式往工作区的 app.js 注入接线代码，
// 那些注入不属于原型视图，不能混进引擎。
//
// 【第三阶段 · 未登录门禁修复为何写在这里】
// HEAD 原型 render() 的未登录分支把孤立 .panel 塞进 display:grid 的 .z-app，
// 面板被压成约 190x46px（视觉空白页），且登录框需手动点击才弹。
// 工作区 public/app.js 已有修复，但本脚本锚定 HEAD，重跑派生会把修复冲掉；
// 而 prototype.js 头部又标注「禁止手工编辑」，手工同步不可持续。
// 因此把修复固化为派生期幂等变换：无论 HEAD 是否已合入修复，
// 产出的引擎都带正确门禁，且不依赖工作区文件、不需要 commit 改 HEAD。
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

// 源 SHA 必须取「补丁前 HEAD 原始字节」，供 architecture.spec.ts 校验取源一致性；
// 下面的视图修复变换只作用于 src，不得参与该 SHA 的计算。
const srcSha = crypto.createHash('sha256').update(raw).digest('hex')
let src = raw.toString('utf8')

// ===== 第三阶段：未登录门禁视图修复（幂等、自包含） =====
// 旧版三处特征（HEAD 实测各出现且仅出现 1 次）：
//   1) function render(){                 → 前置声明一次性弹窗标记
//   2) 含 margin:14vh auto 的门禁面板行   → 块级容器 + 引导小字 + 自动弹登录框
//   3) hashchange 里的 $('#dialog').close → 追加标记重置
// 与工作区 public/app.js 的修复逐字一致，避免两份实现漂移。
const GATE_COMMENT = "/* 未登录门禁：.z-app 是 display:grid 的完整客户端布局（header 行 + 侧栏列），孤立 .panel 会被压进首行/首列（实测约 190x46px），视觉上等同于空白页；改用块级容器撑满视口，保证提示始终可见，并直接弹出登录框。 */"
const GATE_LINE = "$('#app').innerHTML=`<div class=\"z-app\" style=\"display:block;min-height:100vh;height:auto;overflow:auto;padding:0 16px;box-sizing:border-box\"><section class=\"panel\" style=\"max-width:560px;margin:12vh auto;text-align:center;padding:clamp(24px,4vh,44px)\"><h2>${gt}</h2><p>${gd}</p><div class=\"row\" style=\"justify-content:center;margin-top:1.2em;gap:.8em\">${gb}</div><p style=\"margin:1em 0 0\"><small>登录后即可继续使用；也可以先返回首页浏览公开内容。</small></p></section></div>`;if(!zxUser&&zxAuthGatePrompted!==page){zxAuthGatePrompted=page;const dlg=$('#dialog');if(dlg&&!dlg.open)zxAuthDialog('login');}"

function applyAuthGateFix(text, label) {
  // 幂等：源已是修复版（HEAD 将来合入了修复，或本脚本已跑过）则原样返回
  if (text.includes('zxAuthGatePrompted')) return { text, applied: false }

  // 严格校验三处旧门禁特征齐全，锚点缺失即拒绝派生，绝不静默产出错误视图
  const checks = [
    ['function render(){', 'render 函数定义'],
    ['margin:14vh auto', '旧门禁面板'],
    ["addEventListener('hashchange',()=>{$('#dialog').close();", 'hashchange 监听'],
  ]
  for (const [token, name] of checks) {
    if (!text.includes(token)) {
      throw new Error(`门禁修复锚点缺失（${name}）：${label} 与预期结构不符，拒绝派生`)
    }
  }

  let out = text
  // 1) render() 前声明一次性弹窗标记（同页只弹一次，hashchange 重置）
  out = out.replace('function render(){', "let zxAuthGatePrompted='';function render(){")
  // 2) 旧门禁面板整行替换；用函数返回值避免 GATE_LINE 里的 ${...} / $(...) 被当成替换元字符
  const before = out
  out = out.replace(
    /^([ \t]*)\$\('#app'\)\.innerHTML=`<div class="z-app"><section class="panel" style="max-width:560px;margin:14vh auto[^\n]*$/m,
    (_m, ind) => `${ind}${GATE_COMMENT}\n${ind}${GATE_LINE}`
  )
  if (out === before) throw new Error(`门禁面板行替换未命中：${label}，拒绝派生`)
  // 3) hashchange 重置弹窗标记
  out = out.replace(
    "addEventListener('hashchange',()=>{$('#dialog').close();",
    "addEventListener('hashchange',()=>{zxAuthGatePrompted='';$('#dialog').close();"
  )
  if (!out.includes("zxAuthGatePrompted='';$('#dialog').close()")) {
    throw new Error(`hashchange 标记重置未命中：${label}，拒绝派生`)
  }
  return { text: out, applied: true }
}

const gate = applyAuthGateFix(src, srcLabel)
src = gate.text

const lines = src.split(/\r?\n/)

// IIFE 起始：独立成行的 (()=>{'use strict';
const startIdx = lines.findIndex(l => l.trim() === "(()=>{'use strict';")
if (startIdx < 0) throw new Error(`无法定位 ${srcLabel} 的 IIFE 起始边界，拒绝派生`)

// IIFE 结束：兼容两种形态
//   a) 独立成行的 })();                        —— 早期 HEAD
//   b) })(); 被 /*S3-BLOCK*/ 接线粘在同一行行尾 —— 当前 HEAD（第 632 行，1009 字符）
let endIdx = lines.findIndex(l => l.trim() === '})();')
let endPrefix = null // 结束行中 })(); 之前、需要保留的 IIFE 内部代码
if (endIdx < 0) {
  const cand = lines.findIndex(l => l.trimEnd().endsWith('})();'))
  if (cand < 0) throw new Error(`无法定位 ${srcLabel} 的 IIFE 结束边界，拒绝派生`)
  endIdx = cand
  const line = lines[cand]
  const prefix = line.slice(0, line.lastIndexOf('})();')).trimEnd()
  // /*S3-BLOCK*/ 是注入到工作区 app.js 的第三阶段接线，按本脚本契约不属于原型视图；
  // 且 Vue 入口不加载 voice-lab.js（window.ZXVoiceLab 不存在），该接线本就不生效。
  // 因此整行排除；若将来是普通 IIFE 内部代码粘尾，则保留前缀、只剥掉 })();。
  endPrefix = prefix.startsWith('/*S3-BLOCK*/') ? '' : prefix
}
if (endIdx <= startIdx) throw new Error(`无法定位 ${srcLabel} 的 IIFE 边界，拒绝派生`)

// 保留 IIFE 之前（字体库/面板）、IIFE 内部全部、IIFE 之后（在线字体）
const body = [
  ...lines.slice(0, startIdx),
  ...lines.slice(startIdx + 1, endIdx),
  ...(endPrefix ? [endPrefix] : []),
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
 * 视图 DOM 与交互逻辑与原型逐字一致；Vue 层负责路由元信息、状态与 API。
 * 未登录门禁修复由本脚本 applyAuthGateFix() 在派生期幂等注入，
 * 不依赖工作区 public/app.js、不需改动 HEAD，重跑派生不会被冲掉。 */
export function bootEngine() {
'use strict';
${body}
${bridge}
}
`

fs.mkdirSync(path.dirname(outPath), { recursive: true })
fs.writeFileSync(outPath, out)
console.log(
  'DERIVED', outPath, 'from', srcLabel,
  'srcSha', srcSha.slice(0, 12),
  'authGate', gate.applied ? 'applied' : 'already-present',
  'inlineWiringExcluded', endPrefix === ''
)
