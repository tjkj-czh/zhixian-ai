<script setup lang="ts">
import { createForm } from '../stores/catalog'

/**
 * 引擎 chips() 的 Vue 原位移植（DOM 与类名逐字一致）。
 * 点击写回 createForm[group]（原型 chip:group:value 动作）。
 */
const props = defineProps<{ items: string[]; selected: string; group: string }>()

function pick(t: string) {
  ;(createForm as any)[props.group] = t
}
</script>

<template>
  <div class="tabs" :data-group="group">
    <button v-for="t in items" :key="t" :class="{ selected: t === selected }" :data-action="'chip:' + group + ':' + t" @click="pick(t)">{{ t }}</button>
  </div>
</template>
