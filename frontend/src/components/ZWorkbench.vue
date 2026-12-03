<script setup lang="ts">
import { computed } from 'vue'
import ZIcon from './ZIcon.vue'
import { voiceRoutes, createRoutes } from '../stores/catalog'

/**
 * 工作台外壳（引擎 workbenchContent 的 Vue 原位移植，DOM 与类名逐字一致）。
 * voiceRoutes 页面带 zx-voice-workbench 修饰类；创作链带功能导航；projects/member 无导航。
 */
const props = defineProps<{ page: string }>()

const isVoice = computed(() => voiceRoutes.includes(props.page))
const nav = computed<Array<[string, string, string]>>(() => {
  if (voiceRoutes.includes(props.page)) {
    return [['voice', '声音实验室', 'mic'], ['test', '音域测试', 'wave'], ['report', '声音报告', 'chart'], ['recommend', '歌曲推荐', 'music']]
  }
  if (createRoutes.includes(props.page) || props.page === 'studio') {
    return [['create', '创作工坊', 'music'], ['create-chat', '子期对话', 'spark'], ['lyrics', 'AI作词', 'pen'], ['compose', 'AI作曲', 'music'], ['arrange', '智能编曲', 'sliders'], ['sing', 'AI演唱', 'mic'], ['studio', '音乐工作站', 'wave']]
  }
  return []
})
</script>

<template>
  <div class="zx-workbench" :class="{ 'zx-voice-workbench': isVoice }">
    <nav v-if="nav.length" class="zx-workbench-nav" aria-label="功能导航">
      <a v-for="[p, t, i] in nav" :key="p" :href="'#' + p" :class="{ on: page === p }"><ZIcon :n="i" /><span>{{ t }}</span></a>
    </nav>
    <div class="zx-workbench-body"><slot /></div>
  </div>
</template>
