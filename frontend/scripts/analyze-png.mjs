// 分析截图内容：统计整图平均亮度与主色调，判断页面状态（错误遮罩=深灰 / 门禁=深青 / 正常页=亮色丰富）
import fs from 'node:fs'
import pkg from 'pngjs'
const { PNG } = pkg

const file = process.argv[2]
const png = PNG.sync.read(fs.readFileSync(file))
const { width, height, data } = png
let sum = 0, dark = 0, red = 0, light = 0
const n = width * height
for (let i = 0; i < n; i++) {
  const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2]
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
  sum += lum
  if (lum < 60) dark++
  if (r > 150 && g < 110 && b < 110) red++
  if (lum > 200) light++
}
console.log(JSON.stringify({
  file,
  size: width + 'x' + height,
  avgLum: +(sum / n).toFixed(1),
  darkPct: +((dark / n) * 100).toFixed(1),
  redPct: +((red / n) * 100).toFixed(1),
  lightPct: +((light / n) * 100).toFixed(1),
}))
