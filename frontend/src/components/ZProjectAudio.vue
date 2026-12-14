<script setup lang="ts">
import { onUnmounted, ref, watch } from 'vue'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'
import ZIcon from './ZIcon.vue'

const props = defineProps<{ projectId: string; title: string; hasMidi?: boolean; versionId?: string | null }>()
const source = ref('')
const error = ref('')
const pending = ref(false)
let request: AbortController | undefined

function reset() {
  request?.abort()
  request = undefined
  pending.value = false
  error.value = ''
  if (source.value) URL.revokeObjectURL(source.value)
  source.value = ''
}

async function load(kind: 'audio' | 'midi') {
  if (pending.value) return
  pending.value = true
  error.value = ''
  const operation = request = new AbortController()
  try {
    const { data } = await http.get<Blob>('/projects/' + encodeURIComponent(props.projectId) + '/' + kind,
      { responseType: 'blob', signal: operation.signal, params: { version_id: props.versionId } })
    if (operation.signal.aborted) return
    const url = URL.createObjectURL(data)
    if (kind === 'audio') {
      if (source.value) URL.revokeObjectURL(source.value)
      source.value = url
    } else {
      const link = document.createElement('a')
      link.href = url
      link.download = props.title + '.mid'
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    }
  } catch {
    if (!operation.signal.aborted) error.value = '读取作品失败，请重试'
  } finally {
    if (request === operation) pending.value = false
  }
}

watch(() => [props.projectId, props.versionId], reset)
const stop = onSessionReset(reset)
onUnmounted(() => { stop(); reset() })
</script>

<template>
  <div class="row">
    <button v-if="!source" class="primary" :disabled="pending" data-action="preview-composition" @click="load('audio')">
      <ZIcon n="play" />加载试听
    </button>
    <audio v-else :src="source" controls preload="metadata" :aria-label="title + '的试听音频'" />
    <a v-if="source" :href="source" :download="title + '.wav'">下载 WAV</a>
    <button v-if="hasMidi" :disabled="pending" data-action="download-composition" @click="load('midi')">
      <ZIcon n="download" />下载 MIDI
    </button>
    <small v-if="error" role="alert">{{ error }}</small>
  </div>
</template>

