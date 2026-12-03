<script setup lang="ts">
/**
 * 引擎视图宿主（保守架构整改）。
 *
 * 页面 DOM 与交互由 V3.3 派生引擎写入 #app，视觉与原型逐字一致、零改动。
 * 本组件提供稳定的挂载容器：模板保持静态，不绑定任何响应式数据，
 * Vue 在 patch 时不会清除引擎写入 #app 的真实 DOM。
 *
 * 所有页面路由共用本组件，因此路由切换时组件实例复用、容器不被重建，
 * 引擎在 hashchange 时自行重绘，避免 Vue 重建容器造成白屏。
 */
defineProps<{ page?: string; title?: string }>()
</script>

<template>
  <div id="app" class="zx-engine-host"></div>
</template>
