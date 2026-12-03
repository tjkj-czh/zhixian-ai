// 生成视觉锁定基线清单（P0-00 §2.6）。
// 用法: node scripts/gen-visual-lock.mjs
// 产出: docs/visual-lock/baseline-manifest.json
// 基线必须对应一次用户认可的 Git 提交；整改过程中不得重新生成掩盖差异。
import { execSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { fileURLToPath } from 'node:url'

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const projectDir = path.resolve(frontendDir, '..')
const publicDir = path.join(frontendDir, 'public')
const outPath = path.join(projectDir, 'docs', 'visual-lock', 'baseline-manifest.json')

const sha256 = (file) =>
  crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')

const CSS_FILES = ['frontend/public/style.css', 'frontend/public/login-modal.css']
const ASSET_ROOT = 'frontend/public/assets'

function rel(p) {
  return p.split(path.sep).join('/')
}

const lockedStyles = CSS_FILES.map((relPath) => {
  const abs = path.join(projectDir, relPath)
  if (!fs.existsSync(abs)) throw new Error(`锁定样式文件缺失: ${relPath}`)
  const buf = fs.readFileSync(abs)
  return { path: relPath, bytes: buf.length, sha256: sha256(abs) }
})

const assets = []
const walk = (dir) => {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(abs)
    else {
      const buf = fs.readFileSync(abs)
      assets.push({
        path: rel(path.relative(projectDir, abs)),
        bytes: buf.length,
        sha256: sha256(abs),
      })
    }
  }
}
walk(path.join(publicDir, 'assets'))

// 样式加载顺序（来自两个入口 HTML，禁止改变层叠结果）
const loadOrder = ['index.html', 'admin.html'].map((entry) => ({
  entry: `frontend/${entry}`,
  html: fs.readFileSync(path.join(frontendDir, entry), 'utf8'),
  stylesheets: [...fs.readFileSync(path.join(frontendDir, entry), 'utf8').matchAll(/<link rel="stylesheet" href="([^"]+)"/g)].map((m) => m[1]),
}))

const gitSha = execSync('git rev-parse HEAD', { cwd: projectDir }).toString().trim()

const manifest = {
  description: 'P0-00 视觉锁定基线：原有 CSS 与视觉资源字节级保护清单',
  baselineGitSha: gitSha,
  generatedAt: new Date().toISOString(),
  cssFiles: lockedStyles,
  visualAssets: assets,
  styleLoadOrder: loadOrder,
}
fs.mkdirSync(path.dirname(outPath), { recursive: true })
fs.writeFileSync(outPath, JSON.stringify(manifest, null, 2) + '\n')
console.log(`BASELINE WRITTEN ${outPath}`)
console.log(`git=${gitSha} css=${lockedStyles.length} assets=${assets.length}`)
