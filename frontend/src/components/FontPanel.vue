<script setup lang="ts">
import { computed, nextTick } from 'vue'
import { ZX_FONTS, fontPanelAnchor, fontPanelOpen, closeFontPanel, zxFontApply, toast, zxFontName } from '../stores/ui'

/**
 * 全站字体面板（原型 zxFontPanelOpen 的 Vue Teleport 移植）。
 * DOM 结构与类名逐字一致：#zx-font-panel.zx-font-panel > .zx-font-panel-head / .zx-font-item...
 */
const current = computed(() => document.body.getAttribute('data-font') || 'wenkai')

async function onAfterEnter() {
  await nextTick()
  const p = document.getElementById('zx-font-panel')
  const anchor = fontPanelAnchor.value
  if (!p || !anchor) return
  const r = anchor.getBoundingClientRect()
  const pw = 268, ph = Math.min(p.offsetHeight || 420, window.innerHeight * 0.7)
  let left = r.right - pw
  if (left < 8) left = 8
  if (left + pw > window.innerWidth - 8) left = window.innerWidth - pw - 8
  let top = r.bottom + 8
  if (top + ph > window.innerHeight - 8) top = Math.max(8, r.top - ph - 8)
  p.style.left = Math.round(left) + 'px'
  p.style.top = Math.round(top) + 'px'
  requestAnimationFrame(() => p.classList.add('open'))
}

function pick(k: string) {
  zxFontApply(k)
  closeFontPanel()
  toast('已切换字体：' + zxFontName(k))
}
</script>

<template>
  <Teleport to="body">
    <div v-if="fontPanelOpen" id="zx-font-panel" class="zx-font-panel" @vue:mounted="onAfterEnter">
      <div class="zx-font-panel-head"><b>选择全站字体</b><button type="button" aria-label="关闭" @click="closeFontPanel">×</button></div>
      <button
        v-for="f in ZX_FONTS"
        :key="f.k"
        type="button"
        class="zx-font-item"
        :class="{ on: f.k === current }"
        @click="pick(f.k)"
      ><b :style="{ fontFamily: `'${f.f}',sans-serif !important` }">{{ f.n }}</b><small>{{ f.tip }}</small><span class="zx-font-check">✓</span></button>
      <div class="zx-font-tip">字体已下载到本地，切换后自动记忆，断网也能用。</div>
    </div>
  </Teleport>
</template>
