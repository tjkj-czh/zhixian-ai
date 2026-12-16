<script setup lang="ts">
import { nextTick, onUnmounted, ref, watch } from 'vue'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'
import ZIcon from './ZIcon.vue'

const props = defineProps<{ projectId: string; title: string; hasMidi?: boolean; versionId?: string | null;
  presentation?: 'record' }>()
const source = ref('')
const error = ref('')
const pending = ref(false)
const audio = ref<HTMLAudioElement>()
const playing = ref(false)
const position = ref(0)
const duration = ref(0)
let request: AbortController | undefined

function reset() {
  audio.value?.pause()
  playing.value = false
  position.value = 0
  duration.value = 0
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
      if (props.presentation === 'record') {
        await nextTick()
        if (!operation.signal.aborted) await audio.value?.play()
      }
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

async function toggle() {
  if (pending.value) return
  if (!source.value) return load('audio')
  if (!audio.value) return
  error.value = ''
  if (!audio.value.paused) audio.value.pause()
  else {
    try { await audio.value.play() } catch { error.value = '读取作品失败，请重试' }
  }
}

function time(value: number) {
  return Math.floor(value / 60) + ':' + String(Math.floor(value % 60)).padStart(2, '0')
}

function updateTime() {
  position.value = audio.value?.currentTime || 0
  const length = audio.value?.duration || 0
  duration.value = Number.isFinite(length) ? length : 0
}

function seek(event: Event) {
  if (audio.value) audio.value.currentTime = Number((event.target as HTMLInputElement).value)
}

watch(() => [props.projectId, props.versionId], reset)
const stop = onSessionReset(reset)
onUnmounted(() => { stop(); reset() })
</script>

<template>
  <article v-if="presentation === 'record'" class="music-card project-record-player" aria-label="作品试听">
    <div class="project-record-stage">
      <div class="project-record-cover"><slot name="cover" /></div>
      <div class="project-record-deck">
        <div class="z-vinyl-big" :class="{ spinning: playing }">
          <img src="/assets/vinyl-label.webp" alt="">
          <div class="z-tonearm"></div>
        </div>
      </div>
      <button type="button" class="z-play project-record-toggle" :disabled="pending"
        :aria-label="!source ? '加载试听' : playing ? '暂停' : '播放'" :aria-pressed="playing"
        data-action="preview-composition" @click="toggle">
        <ZIcon :n="playing ? 'pause' : 'play'" />
      </button>
    </div>
    <div class="info stack">
      <div class="project-record-info"><slot name="info" /></div>
      <audio v-if="source" ref="audio" :src="source" preload="metadata" hidden :aria-label="title + '的试听音频'"
        @play="playing = true" @pause="playing = false" @ended="playing = false"
        @loadedmetadata="updateTime" @durationchange="updateTime" @timeupdate="updateTime"
        @error="playing = false; error = '读取作品失败，请重试'" />
      <div class="z-full-progress project-record-progress">
        <div>
          <span>{{ time(position) }}</span>
          <input type="range" min="0" :max="duration || 0" step="0.1" :value="position"
            :disabled="!duration" aria-label="试听进度" @input="seek">
          <span>{{ time(duration) }}</span>
        </div>
      </div>
      <div v-if="source || hasMidi" class="row project-record-downloads">
        <a v-if="source" :href="source" :download="title + '.wav'"><ZIcon n="download" />下载 WAV</a>
        <button v-if="hasMidi" type="button" :disabled="pending" data-action="download-composition" @click="load('midi')">
          <ZIcon n="download" />下载 MIDI
        </button>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
    </div>
  </article>
  <div v-else class="row">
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

