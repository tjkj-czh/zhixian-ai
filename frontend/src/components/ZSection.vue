<script setup lang="ts">
/**
 * 区块标题（引擎 v2section 的 Vue 原位移植）：云纹/火焰图标 + 标题 + 额外控件。
 * icon='flame' 用于热门歌曲榜（v2rank 的 z-rank-flame 图标）。
 */
const CLOUD_PATH =
  'M4 19h11c5 0 5-6 1-6-3 0-3 4 0 4m-7 2c-7 0-7-8 0-8 0-7 11-11 16-4 8-4 13 6 6 10h-7m0 0c-1-4 5-6 7-2 1 3-1 6-5 6H14'
defineProps<{ title: string; icon?: 'cloud' | 'flame' }>()
</script>

<template>
  <div class="z-section">
    <h2>
      <svg v-if="icon !== 'flame'" class="z-cloud" viewBox="0 0 42 25" aria-hidden="true">
        <path :d="CLOUD_PATH" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
      <svg v-else class="z-rank-flame" viewBox="0 0 24 30" aria-hidden="true">
        <path fill="#ca6b43" d="M13 1c3 7-2 10 4 13 2-3 2-5 2-7 8 12 5 23-7 23C2 30-3 19 5 11c0 6 3 5 3 4 4-5 1-8 5-14Z" />
        <path fill="#ffe2a1" d="M12 15c3 5-1 7 2 9 2-1 3-3 3-4 3 7-2 11-6 9-6-2-5-8 1-14Z" />
      </svg>
      {{ title }}<i></i>
    </h2>
    <slot />
  </div>
</template>
