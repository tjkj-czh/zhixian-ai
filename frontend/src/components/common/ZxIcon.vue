<script setup lang="ts">
/** 统一线性图标（stroke 风格，贴合设计稿） */
const props = withDefaults(defineProps<{ name: string; size?: number | string; stroke?: number }>(), {
  size: 16,
  stroke: 1.6,
})
</script>

<template>
  <svg
    :width="props.size" :height="props.size" viewBox="0 0 24 24" fill="none"
    :stroke-width="props.stroke" stroke="currentColor"
    stroke-linecap="round" stroke-linejoin="round" class="zx-icon" aria-hidden="true"
  >
    <template v-if="props.name === 'home'"><path d="M3 10.2 12 3l9 7.2" /><path d="M5.5 9.4V20h13V9.4" /><path d="M9.6 20v-5.4h4.8V20" /></template>
    <template v-else-if="props.name === 'compass'"><circle cx="12" cy="12" r="9" /><path d="m14.8 9.2-1.9 4.3-4.3 1.9 1.9-4.3z" /></template>
    <template v-else-if="props.name === 'music'"><path d="M9 18V6.2l9-1.7v11.3" /><circle cx="6.6" cy="18" r="2.4" /><circle cx="15.6" cy="15.8" r="2.4" /></template>
    <template v-else-if="props.name === 'disc'"><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="2.6" /></template>
    <template v-else-if="props.name === 'mic'"><rect x="9" y="2.6" width="6" height="11" rx="3" /><path d="M5.6 11.4a6.4 6.4 0 0 0 12.8 0" /><path d="M12 17.8V21" /></template>
    <template v-else-if="props.name === 'pen'"><path d="M4 20h4L20 8l-4-4L4 16z" /><path d="m14.5 5.5 4 4" /></template>
    <template v-else-if="props.name === 'piano'"><rect x="3" y="4.5" width="18" height="15" rx="2" /><path d="M8 4.5v9M12 4.5v9M16 4.5v9" /><path d="M3 13.5h18" /></template>
    <template v-else-if="props.name === 'wave'"><path d="M3 12h2.2l1.6-5 2.4 10 2.4-12 2.4 14 2.2-7 1.8 3H21" /></template>
    <template v-else-if="props.name === 'guitar'"><path d="M14.4 3.6a3 3 0 1 1 4.2 4.2L17 9.4" /><path d="M13.6 8.2 5.4 16.4a3.4 3.4 0 1 0 4.8 4.8l8.2-8.2" /><circle cx="7.6" cy="18.4" r="1.1" /></template>
    <template v-else-if="props.name === 'heart'"><path d="M12 20s-7.4-4.6-7.4-9.5A4.1 4.1 0 0 1 12 7.4a4.1 4.1 0 0 1 7.4 3.1C19.4 15.4 12 20 12 20z" /></template>
    <template v-else-if="props.name === 'clock'"><circle cx="12" cy="12" r="9" /><path d="M12 7.2V12l3.4 2" /></template>
    <template v-else-if="props.name === 'download'"><path d="M12 3.6v10.8" /><path d="m7.8 10.6 4.2 4 4.2-4" /><path d="M4.4 18.4v1.8h15.2v-1.8" /></template>
    <template v-else-if="props.name === 'folder'"><path d="M3.2 6.4h6l1.8 2.2h9.8v9.6a1.6 1.6 0 0 1-1.6 1.6H4.8a1.6 1.6 0 0 1-1.6-1.6z" /></template>
    <template v-else-if="props.name === 'user'"><circle cx="12" cy="8.4" r="3.6" /><path d="M4.8 20.4a7.2 7.2 0 0 1 14.4 0" /></template>
    <template v-else-if="props.name === 'settings'"><circle cx="12" cy="12" r="3" /><path d="M12 2.6v2.6M12 18.8v2.6M4.4 12H1.8M22.2 12h-2.6M6.3 6.3 4.5 4.5M19.5 19.5l-1.8-1.8M17.7 6.3l1.8-1.8M4.5 19.5l1.8-1.8" /></template>
    <template v-else-if="props.name === 'play'"><path d="M8 5.4 18.4 12 8 18.6z" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'pause'"><rect x="8" y="5.4" width="2.8" height="13.2" rx="1" fill="currentColor" stroke="none" /><rect x="13.2" y="5.4" width="2.8" height="13.2" rx="1" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'prev'"><path d="M18 6.2v11.6L9.6 12z" fill="currentColor" stroke="none" /><rect x="5" y="6.2" width="2.2" height="11.6" rx="1" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'next'"><path d="M6 6.2v11.6L14.4 12z" fill="currentColor" stroke="none" /><rect x="16.8" y="6.2" width="2.2" height="11.6" rx="1" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'shuffle'"><path d="M3.6 7.2h3.2l9.6 9.6h3.2" /><path d="m17.4 14.6 2.2 2.2-2.2 2.2" /><path d="M3.6 16.8h3.2l3-3" /><path d="m13.4 8.4 1.6-1.6h4.6" /><path d="m17.4 4.6 2.2 2.2-2.2 2.2" /></template>
    <template v-else-if="props.name === 'repeat'"><path d="M4.6 10.4V9a2.4 2.4 0 0 1 2.4-2.4h10.6" /><path d="m15.4 4.4 2.4 2.2-2.4 2.2" /><path d="M19.4 13.6V15a2.4 2.4 0 0 1-2.4 2.4H6.4" /><path d="m8.6 19.6-2.4-2.2 2.4-2.2" /></template>
    <template v-else-if="props.name === 'volume'"><path d="M4 9.6h3.4L12 5.6v12.8L7.4 14.4H4z" /><path d="M15.6 9.2a3.8 3.8 0 0 1 0 5.6" /><path d="M18.2 6.6a7.4 7.4 0 0 1 0 10.8" /></template>
    <template v-else-if="props.name === 'list'"><path d="M4 6.4h16M4 12h16M4 17.6h16" /></template>
    <template v-else-if="props.name === 'search'"><circle cx="10.8" cy="10.8" r="6.4" /><path d="m15.6 15.6 4.4 4.4" /></template>
    <template v-else-if="props.name === 'bell'"><path d="M18 15.6V10a6 6 0 0 0-12 0v5.6L4.4 18h15.2z" /><path d="M10 20.6a2.2 2.2 0 0 0 4 0" /></template>
    <template v-else-if="props.name === 'plus'"><path d="M12 5v14M5 12h14" /></template>
    <template v-else-if="props.name === 'more'"><circle cx="5.4" cy="12" r="1.3" fill="currentColor" stroke="none" /><circle cx="12" cy="12" r="1.3" fill="currentColor" stroke="none" /><circle cx="18.6" cy="12" r="1.3" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'right'"><path d="m9.4 5.6 6.4 6.4-6.4 6.4" /></template>
    <template v-else-if="props.name === 'left'"><path d="m14.6 5.6-6.4 6.4 6.4 6.4" /></template>
    <template v-else-if="props.name === 'down'"><path d="m5.6 9.4 6.4 6.4 6.4-6.4" /></template>
    <template v-else-if="props.name === 'up'"><path d="m5.6 14.6 6.4-6.4 6.4 6.4" /></template>
    <template v-else-if="props.name === 'grid'"><rect x="3.8" y="3.8" width="7" height="7" rx="1.4" /><rect x="13.2" y="3.8" width="7" height="7" rx="1.4" /><rect x="3.8" y="13.2" width="7" height="7" rx="1.4" /><rect x="13.2" y="13.2" width="7" height="7" rx="1.4" /></template>
    <template v-else-if="props.name === 'trash'"><path d="M4.6 7h14.8" /><path d="M9.4 7V4.6h5.2V7" /><path d="M6.6 7l.9 12.4h9l.9-12.4" /></template>
    <template v-else-if="props.name === 'share'"><circle cx="17.4" cy="5.8" r="2.6" /><circle cx="6.6" cy="12" r="2.6" /><circle cx="17.4" cy="18.2" r="2.6" /><path d="m9 10.7 6-3.4M9 13.3l6 3.4" /></template>
    <template v-else-if="props.name === 'edit'"><path d="M4 20h4.2L20 8.2 15.8 4 4 15.8z" /><path d="m13.8 6 4.2 4.2" /></template>
    <template v-else-if="props.name === 'sparkle'"><path d="M12 3.2 13.7 9l5.8 1.7-5.8 1.7L12 18.2l-1.7-5.8L4.5 10.7 10.3 9z" /><path d="M18.6 16.4 19.4 19l2.6.8-2.6.8-.8 2.6-.8-2.6-2.6-.8 2.6-.8z" /></template>
    <template v-else-if="props.name === 'cloud'"><path d="M7.2 17.6a3.8 3.8 0 0 1-.4-7.6 5.2 5.2 0 0 1 10.1 1.1 3.4 3.4 0 0 1-.4 6.5z" /></template>
    <template v-else-if="props.name === 'crown'"><path d="M3.6 7.6 6.8 12 12 5.4 17.2 12l3.2-4.4-1.6 10.6H5.2z" /></template>
    <template v-else-if="props.name === 'filter'"><path d="M4 6h16l-6.2 7.4V19l-3.6-1.8v-3.8z" /></template>
    <template v-else-if="props.name === 'check'"><path d="m5 12.6 4.4 4.4L19 6.6" /></template>
    <template v-else-if="props.name === 'close'"><path d="m6 6 12 12M18 6 6 18" /></template>
    <template v-else-if="props.name === 'expand'"><path d="M8 3.6H3.6V8M16 3.6h4.4V8M8 20.4H3.6V16M16 20.4h4.4V16" /></template>
    <template v-else-if="props.name === 'headphone'"><path d="M4.4 15.4V12a7.6 7.6 0 0 1 15.2 0v3.4" /><rect x="2.8" y="14" width="4" height="6.4" rx="2" /><rect x="17.2" y="14" width="4" height="6.4" rx="2" /></template>
    <template v-else-if="props.name === 'album'"><rect x="3.6" y="3.6" width="16.8" height="16.8" rx="2" /><circle cx="12" cy="12" r="4" /><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" /></template>
    <template v-else-if="props.name === 'doc'"><path d="M6 3.6h7.4L18.6 8.8V20.4H6z" /><path d="M13 3.6v5.4h5.4" /><path d="M9 12.6h6M9 16h4.4" /></template>
    <template v-else-if="props.name === 'chart'"><path d="M4 20V4" /><path d="M4 20h16" /><rect x="7" y="12.4" width="2.8" height="5" rx=".6" /><rect x="12" y="8.6" width="2.8" height="8.8" rx=".6" /><rect x="17" y="10.6" width="2.8" height="6.8" rx=".6" /></template>
    <template v-else><circle cx="12" cy="12" r="8" /></template>
  </svg>
</template>

<style scoped>
.zx-icon { display: block; flex: none; }
</style>
