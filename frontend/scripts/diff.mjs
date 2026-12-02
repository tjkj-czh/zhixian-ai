// 基线 vs Vue 版逐页像素对比。字节相同直接判 1:1；否则用 pixelmatch 统计差异像素。
import fs from 'node:fs'
import path from 'node:path'
import pixelmatch from 'pixelmatch'
import pkg from 'pngjs'
const { PNG } = pkg

const baseDir = process.argv[2] || 'baseline'
const nextDir = process.argv[3] || 'vue'
const outDir = process.argv[4] || 'diff'
fs.mkdirSync(outDir, { recursive: true })

const base = JSON.parse(fs.readFileSync(path.join(baseDir, 'manifest.json'), 'utf8'))
const next = JSON.parse(fs.readFileSync(path.join(nextDir, 'manifest.json'), 'utf8'))

let identical = 0
let diff = 0
let missing = 0
const rows = []

for (const key of Object.keys(base)) {
  const b = base[key]
  const n = next[key]
  if (!n || n.error || b.error) {
    missing++
    rows.push({ key, status: 'MISSING' })
    continue
  }
  if (b.sha256 === n.sha256) {
    identical++
    rows.push({ key, status: 'IDENTICAL' })
    continue
  }
  const a = PNG.sync.read(fs.readFileSync(path.join(baseDir, key + '.png')))
  const c = PNG.sync.read(fs.readFileSync(path.join(nextDir, key + '.png')))
  if (a.width !== c.width || a.height !== c.height) {
    diff++
    rows.push({ key, status: 'SIZE', base: `${a.width}x${a.height}`, next: `${c.width}x${c.height}` })
    continue
  }
  const out = new PNG({ width: a.width, height: a.height })
  const nDiff = pixelmatch(a.data, c.data, out.data, a.width, a.height, { threshold: 0.1 })
  fs.writeFileSync(path.join(outDir, key + '.diff.png'), PNG.sync.write(out))
  const ratio = nDiff / (a.width * a.height)
  diff++
  rows.push({ key, status: 'DIFF', pixels: nDiff, ratio: +(ratio * 100).toFixed(3) })
}

fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify({ identical, diff, missing, rows }, null, 2) + '\n')
console.log(`IDENTICAL ${identical} / DIFF ${diff} / MISSING ${missing} (total ${Object.keys(base).length})`)
for (const r of rows.filter(r => r.status !== 'IDENTICAL')) {
  console.log(' -', r.key, r.status, r.pixels ?? '', r.ratio ? r.ratio + '%' : '', r.base || '', r.next || '')
}
process.exitCode = diff + missing > 0 ? 1 : 0
