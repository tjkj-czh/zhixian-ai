<script setup lang="ts">
import ZIcon from './ZIcon.vue'

/** 功能区（引擎 v2features 的 Vue 原位移植）。 */
const FEATURES: Array<[string, string, string, string]> = [
  ['voice', 'mic', '声音测评', '探索你的音域与音色'],
  ['lyrics', 'pen', 'AI作词', '从灵感到动人歌词'],
  ['compose', 'music', 'AI作曲', '生成专属旋律与和弦'],
  ['arrange', 'sliders', '智能编曲', '多风格专业配器'],
  ['sing', 'mic', 'AI演唱', '用你的声音或AI歌声演绎'],
  ['studio', 'wave', '音乐工作站', '从创作到成品一体化'],
]
</script>

<template>
  <div class="z-features">
    <a v-for="[p, i, t, d] in FEATURES" :key="p" :href="'#' + p">
      <ZIcon :n="i" /><div><b>{{ t }}</b><small>{{ d }}</small></div>
    </a>
  </div>
</template>
