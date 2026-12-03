<script setup lang="ts">
import { computed } from 'vue'
import { ICON_PATHS } from '../lib/icons'

/** 原型 I() 图标函数的 Vue 等价组件：DOM 输出逐字一致。 */
const props = defineProps<{ n: string }>()
const d = computed(() => ICON_PATHS[props.n] || ICON_PATHS.music)
</script>

<template>
  <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path :d="d" /></svg>
</template>
