/** 引擎装饰波形的确定性计算（v2wave / wave 的数学等价移植，输出与原型一致）。 */

/** v2wave：客户端皮肤装饰波形（viewBox 400×48） */
export function waveRects(n: number, seed: number) {
  return Array.from({ length: n }, (_, i) => {
    const h = 2 + Math.abs(Math.sin(i * 0.43 + seed) * Math.cos(i * 0.14 + seed)) * (8 + 26 * Math.exp(-Math.pow((i - n * 0.27) / (n * 0.17), 2)))
    return {
      x: +(i * 400 / n).toFixed(6),
      y: +(24 - h / 2).toFixed(6),
      w: +Math.max(0.8, 400 / n - 1.4).toFixed(6),
      h: +h.toFixed(6),
      fill: i < n * 0.4 ? '#e8c783' : '#79c7cb',
    }
  })
}

/** wave：旧皮肤示意波形（viewBox 600×80，填充色由 CSS 控制） */
export function zxWaveRects(n: number, seed: number) {
  return Array.from({ length: n }, (_, i) => {
    const h = 5 + Math.abs(Math.sin(i * 0.38 + seed) * Math.cos(i * 0.19 + seed) * 65)
    return {
      x: +(i * 600 / n).toFixed(6),
      y: +(40 - h / 2).toFixed(6),
      w: +Math.max(1, 600 / n - 2).toFixed(6),
      h: +h.toFixed(6),
    }
  })
}
