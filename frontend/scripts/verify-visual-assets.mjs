// 样式与视觉资产强制校验（P0-00 §2.7）。
// 用法: npm run verify:visual-lock
// 任何差异（修改/删除/改名/未授权新增）均以非零退出码结束，仅打印警告不予通过。
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { fileURLToPath } from 'node:url'

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const projectDir = path.resolve(frontendDir, '..')
const manifestPath = path.join(projectDir, 'docs', 'visual-lock', 'baseline-manifest.json')

if (!fs.existsSync(manifestPath)) {
  console.error('VISUAL-LOCK FAIL: 缺少基线清单 docs/visual-lock/baseline-manifest.json')
  process.exit(1)
}
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
const approvedPageStyles = manifest.approvedPageStyles || []
const sha256 = (file) =>
  crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')

const problems = []
let modified = 0, deleted = 0, renamed = 0, unauthorized = 0, missingAssets = 0, changedAssets = 0

// 1. 锁定 CSS：缺失 / 字节变化 / SHA 变化
for (const item of [...manifest.cssFiles, ...approvedPageStyles]) {
  const abs = path.join(projectDir, item.path)
  if (!fs.existsSync(abs)) {
    problems.push(`DELETED  ${item.path}`)
    deleted++
    continue
  }
  const buf = fs.readFileSync(abs)
  if (buf.length !== item.bytes || sha256(abs) !== item.sha256) {
    problems.push(`MODIFIED ${item.path} (期望 ${item.bytes}B/${item.sha256.slice(0, 12)}，实际 ${buf.length}B/${sha256(abs).slice(0, 12)})`)
    modified++
  }
}

// 2. 锁定视觉资源：缺失 / 变化
for (const item of manifest.visualAssets) {
  const abs = path.join(projectDir, item.path)
  if (!fs.existsSync(abs)) {
    problems.push(`DELETED  ${item.path}`)
    missingAssets++
    continue
  }
  if (sha256(abs) !== item.sha256 || fs.statSync(abs).size !== item.bytes) {
    problems.push(`MODIFIED ${item.path}`)
    changedAssets++
  }
}

// 3. 未授权新增样式文件：public/ 或 src/ 下出现基线外的 css/scss/less
const manifestPaths = new Set([...manifest.cssFiles, ...manifest.visualAssets, ...approvedPageStyles].map((i) => i.path))
const scanForCss = (dir) => {
  if (!fs.existsSync(dir)) return
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name)
    if (entry.isDirectory()) scanForCss(abs)
    else if (/\.(css|scss|less|sass)$/i.test(entry.name)) {
      const rel = path.relative(projectDir, abs).split(path.sep).join('/')
      if (!manifestPaths.has(rel)) {
        problems.push(`UNAUTHORIZED-CSS ${rel}`)
        unauthorized++
      }
    }
  }
}
scanForCss(path.join(frontendDir, 'public'))
scanForCss(path.join(frontendDir, 'src'))

// 4. 改名检测：基线文件在原路径缺失、但在锁定目录出现同 SHA 文件
const knownHashes = new Map(manifest.visualAssets.map((i) => [i.sha256, i.path]))
for (const item of [...manifest.cssFiles, ...manifest.visualAssets]) {
  if (fs.existsSync(path.join(projectDir, item.path))) continue
  // 在 public 与 src 中寻找同 SHA 文件（证明是移动/改名而非删除）
  const findSame = (dir) => {
    if (!fs.existsSync(dir)) return null
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const abs = path.join(dir, entry.name)
      if (entry.isDirectory()) {
        const hit = findSame(abs)
        if (hit) return hit
      } else if (/\.(css|scss|less|png|webp|svg|jpg|woff2?|ttf)$/i.test(entry.name)) {
        try { if (sha256(abs) === item.sha256) return abs } catch { /* ignore */ }
      }
    }
    return null
  }
  const moved = findSame(path.join(frontendDir, 'public')) || findSame(path.join(frontendDir, 'src'))
  if (moved) {
    problems.push(`RENAMED  ${item.path} -> ${path.relative(projectDir, moved)}`)
    renamed++
  }
}

// 5. 样式加载顺序：入口 HTML 中 stylesheet 声明必须与基线一致
for (const entryInfo of manifest.styleLoadOrder || []) {
  const abs = path.join(projectDir, entryInfo.entry)
  if (!fs.existsSync(abs)) continue
  const html = fs.readFileSync(abs, 'utf8')
  const order = [...html.matchAll(/<link rel="stylesheet" href="([^"]+)"/g)].map((m) => m[1])
  const expected = entryInfo.stylesheets
  const orderChanged =
    order.length !== expected.length ||
    order.some((href, idx) => href.split('?')[0] !== expected[idx].split('?')[0])
  if (orderChanged) {
    problems.push(`LOAD-ORDER ${entryInfo.entry}: 期望 [${expected.join(', ')}]，实际 [${order.join(', ')}]`)
    modified++
  }
}

// 6. Vue 组件不得携带 <style> 块、动态样式注入或外部 CSS 引入（P0-00 §2.3）
const scanForStyleViolations = (dir) => {
  if (!fs.existsSync(dir)) return
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name)
    if (entry.isDirectory()) scanForStyleViolations(abs)
    else if (/\.(vue|ts|mjs|js)$/i.test(entry.name)) {
      const c = fs.readFileSync(abs, 'utf8')
      const rel = path.relative(projectDir, abs).split(path.sep).join('/')
      if (/<style[\s>]/.test(c)) {
        problems.push(`SFC-STYLE ${rel}: Vue SFC 含 <style> 块（禁止绕过样式锁定）`)
        unauthorized++
      }
      if (/createElement\(['"]style['"]/.test(c)) {
        problems.push(`JS-STYLE ${rel}: 动态注入 style 标签`)
        unauthorized++
      }
      if (/@import\s+url?\(/.test(c)) {
        problems.push(`CSS-IMPORT ${rel}: 外部 CSS 引入`)
        unauthorized++
      }
    }
  }
}
scanForStyleViolations(path.join(frontendDir, 'src'))

// 7. 生产构建产物一致性（P0-00 §2.8）：dist 存在时校验锁定 CSS 与视觉资源原样进入产物
const distDir = path.join(frontendDir, 'dist')
if (fs.existsSync(distDir)) {
  for (const item of manifest.cssFiles) {
    const distFile = path.join(distDir, path.basename(item.path))
    if (!fs.existsSync(distFile)) {
      problems.push(`DIST-MISSING ${path.basename(item.path)}（生产构建丢失锁定样式）`)
      modified++
      continue
    }
    if (sha256(distFile) !== item.sha256) {
      problems.push(`DIST-CHANGED ${path.basename(item.path)}（dist 中样式与源码 SHA 不一致）`)
      modified++
    }
  }
  const distIndex = path.join(distDir, 'index.html')
  if (fs.existsSync(distIndex)) {
    const html = fs.readFileSync(distIndex, 'utf8')
    for (const item of manifest.cssFiles) {
      const name = path.basename(item.path)
      if (!html.includes(name)) {
        problems.push(`DIST-LOAD-ORDER index.html 未引用 ${name}`)
        modified++
      }
    }
    const iStyle = html.indexOf('style.css')
    const iLogin = html.indexOf('login-modal.css')
    if (iStyle > -1 && iLogin > -1 && iLogin < iStyle) {
      problems.push('DIST-LOAD-ORDER login-modal.css 先于 style.css 加载（顺序错误）')
      modified++
    }
  }
  let distAssetsMissing = 0
  for (const item of manifest.visualAssets) {
    const rel = path.relative(path.join(projectDir, 'frontend', 'public'), path.join(projectDir, item.path))
    const distFile = path.join(distDir, rel)
    if (!fs.existsSync(distFile)) { distAssetsMissing++; problems.push(`DIST-MISSING ${item.path}`) }
    else if (sha256(distFile) !== item.sha256) { distAssetsMissing++; problems.push(`DIST-CHANGED ${item.path}`) }
  }
  if (distAssetsMissing) changedAssets += distAssetsMissing
}

// 汇总（§2.7 要求 Modified/Deleted/Renamed/Unauthorized 全为 0）
console.log('VISUAL-LOCK 校验结果:')
console.log(`  Modified: ${modified}`)
console.log(`  Deleted: ${deleted + missingAssets}`)
console.log(`  Renamed: ${renamed}`)
console.log(`  Unauthorized Overrides: ${unauthorized}`)
console.log(`  Changed Visual Assets: ${changedAssets}`)
if (problems.length) {
  console.error('\n差异明细:')
  for (const p of problems) console.error('  ' + p)
  console.error('VISUAL-LOCK FAIL: 存在未授权变更，禁止继续')
  process.exit(1)
}
console.log('VISUAL-LOCK PASS')
