<script setup lang="ts">
import { onUnmounted, ref, watch } from 'vue'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'

const props = defineProps<{ projectId: string; title: string; hasCover?: boolean }>()
const source = ref('')
const error = ref(false)
let request: AbortController | undefined

function reset() {
  request?.abort()
  if (source.value) URL.revokeObjectURL(source.value)
  source.value = ''
  error.value = false
}

async function load() {
  reset()
  if (!props.hasCover) return
  const operation = request = new AbortController()
  try {
    const { data } = await http.get<Blob>('/projects/' + encodeURIComponent(props.projectId) + '/cover',
      { responseType: 'blob', signal: operation.signal })
    if (!operation.signal.aborted) source.value = URL.createObjectURL(data)
  } catch {
    if (!operation.signal.aborted) error.value = true
  }
}

watch(() => [props.projectId, props.hasCover], load, { immediate: true })
const stop = onSessionReset(reset)
onUnmounted(() => { stop(); reset() })
</script>

<template>
  <img v-if="source" :src="source" :alt="title + '的封面'">
  <button v-else-if="error" type="button" @click="load">重新加载封面</button>
  <span v-else-if="!hasCover">暂无封面</span>
</template>
