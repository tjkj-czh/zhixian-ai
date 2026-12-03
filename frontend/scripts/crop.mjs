// 诊断辅助：裁剪 PNG 区域并放大，便于肉眼比对微小差异
import fs from 'node:fs'
import { PNG } from 'pngjs'
const [,, file, out, x0, y0, w, h, scale] = process.argv
const img = PNG.sync.read(fs.readFileSync(file))
const X = +x0, Y = +y0, W = +w, H = +h, S = +(scale || 3)
const dst = new PNG({ width: W * S, height: H * S })
for (let y = 0; y < H * S; y++) for (let x = 0; x < W * S; x++) {
  const sx = X + Math.floor(x / S), sy = Y + Math.floor(y / S)
  const si = (Math.min(img.height - 1, sy) * img.width + Math.min(img.width - 1, sx)) << 2
  const di = (y * W * S + x) << 2
  dst.data[di] = img.data[si]; dst.data[di + 1] = img.data[si + 1]; dst.data[di + 2] = img.data[si + 2]; dst.data[di + 3] = 255
}
fs.writeFileSync(out, PNG.sync.write(dst))
console.log('cropped', out)
