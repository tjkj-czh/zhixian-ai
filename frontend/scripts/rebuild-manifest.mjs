// 从目录内全部 PNG 重建 manifest.json（sha256 + bytes），用于修复被覆盖的清单。
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'

const dir = process.argv[2]
if (!dir) { console.error('usage: node rebuild-manifest.mjs <dir>'); process.exit(1) }
const manifest = {}
for (const f of fs.readdirSync(dir)) {
  if (!f.endsWith('.png')) continue
  const buf = fs.readFileSync(path.join(dir, f))
  manifest[f.replace(/\.png$/, '')] = {
    sha256: crypto.createHash('sha256').update(buf).digest('hex'),
    bytes: buf.length,
  }
}
fs.writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n')
console.log('REBUILT', dir, Object.keys(manifest).length)
