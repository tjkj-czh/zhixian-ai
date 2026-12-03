// 归一化 DOM 对比：消除 src 前缀 / class 尾随空格 / 自闭合差异，找出真实结构差异。
import fs from 'node:fs'
const norm = (s) =>
  s
    .replace(/src="\/assets\//g, 'src="assets/')
    .replace(/ class="([^"]*?) "/g, ' class="$1"')
    .replace(/<\/path>/g, '')
    .replace(/></g, '> <')
    .replace(/\s+/g, ' ')
const v = norm(fs.readFileSync('_vue_player.html', 'utf8'))
const e = norm(fs.readFileSync('_engine_player.html', 'utf8'))
console.log('v-len', v.length, 'e-len', e.length)
const vt = v.split(' '), et = e.split(' ')
let i = 0
while (i < Math.min(vt.length, et.length) && vt[i] === et[i]) i++
console.log('first-diff-word', i)
console.log('V:', vt.slice(Math.max(0, i - 3), i + 5).join(' '))
console.log('E:', et.slice(Math.max(0, i - 3), i + 5).join(' '))
