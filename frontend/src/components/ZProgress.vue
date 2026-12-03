<script setup lang="ts">
import { computed } from 'vue'

/** 引擎 progress() 的 Vue 原位移植（创作链步骤条，DOM 与类名逐字一致）。 */
const props = defineProps<{ page: string }>()

const STEPS = ['create', 'plan', 'lyrics', 'compose', 'arrange', 'sing', 'studio']
const LABELS = ['创作灵感', '创作方案', '歌词创作', '旋律作曲', '编曲配器', '演唱制作', '成品与修改']
const items = computed(() => STEPS.map((p, i) => ({ p, label: `${i + 1}. ${LABELS[i]}`, active: props.page === p })))
</script>

<template>
  <div class="progress-steps">
    <a v-for="it in items" :key="it.p" :href="'#' + it.p" :class="{ active: it.active }">{{ it.label }}</a>
  </div>
</template>
