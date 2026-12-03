<script setup lang="ts">
import { computed } from 'vue'
import { createForm } from '../stores/catalog'

/**
 * 引擎 field()/zselect() 的 Vue 原位移植（DOM 与类名逐字一致）。
 * vals 为数组 → 自绘下拉（.z-select，行为由全局 composable 接管）；
 * vals 为字符串 → 文本输入（data-state 由全局 input 监听写入 createForm）。
 */
const props = defineProps<{ label: string; name: string; vals: string[] | string }>()

const isSelect = computed(() => Array.isArray(props.vals))
const values = computed(() => (Array.isArray(props.vals) ? props.vals : []))
const cur = computed(() => {
  if (!Array.isArray(props.vals)) return ''
  const s = (createForm as any)[props.name]
  return values.value.includes(s) ? s : values.value[0]
})
const textVal = computed(() => (Array.isArray(props.vals) ? '' : String((createForm as any)[props.name] ?? props.vals ?? '')))
</script>

<template>
  <div class="field">
    <label>{{ label }}</label>
    <div v-if="isSelect" class="z-select" data-zselect :data-name="name">
      <button type="button" class="z-select-btn" aria-haspopup="listbox" aria-expanded="false">
        <span>{{ cur }}</span><i class="z-select-caret"></i>
      </button>
      <div class="z-select-menu" role="listbox">
        <button v-for="v in values" :key="v" type="button" class="z-select-opt" role="option" :data-val="v" :aria-selected="v === cur ? 'true' : 'false'">{{ v }}</button>
      </div>
    </div>
    <input v-else :data-state="name" :value="textVal" @input="(e) => ((createForm as any)[name] = (e.target as HTMLInputElement).value)">
  </div>
</template>
