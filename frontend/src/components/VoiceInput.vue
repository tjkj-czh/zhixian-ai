<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useStore, type VoiceProfile } from '../stores'

const emit = defineEmits<{
  (e: 'selected', profile: VoiceProfile): void
}>()

const store = useStore()
const tab = ref<'upload' | 'test'>('upload')
const file = ref<File | null>(null)
const profileName = ref('我的声色')
const busy = ref(false)
const error = ref('')
const message = ref('')

// 音域测试状态
const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
function midiName(m: number) { return NOTE_NAMES[m % 12] + (Math.floor(m / 12) - 1) }
function midiFreq(m: number) { return 440 * Math.pow(2, (m - 69) / 12) }
const testRange = Array.from({ length: 25 }, (_, i) => 48 + i) // C3 ~ C5
const hits = ref<number[]>([])
let audioCtx: AudioContext | null = null

function playNote(m: number) {
  try {
    audioCtx = audioCtx || new AudioContext()
    const osc = audioCtx.createOscillator()
    const gain = audioCtx.createGain()
    osc.type = 'sine'
    osc.frequency.value = midiFreq(m)
    gain.gain.setValueAtTime(0.0001, audioCtx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.18, audioCtx.currentTime + 0.03)
    gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 0.5)
    osc.connect(gain).connect(audioCtx.destination)
    osc.start()
    osc.stop(audioCtx.currentTime + 0.55)
  } catch { /* 浏览器不支持时静默 */ }
}

function toggleHit(m: number) {
  playNote(m)
  const i = hits.value.indexOf(m)
  if (i >= 0) hits.value.splice(i, 1)
  else hits.value.push(m)
  hits.value.sort((a, b) => a - b)
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  file.value = input.files?.[0] || null
  error.value = ''
}

async function doUpload() {
  if (!file.value) { error.value = '请先选择 WAV 音频文件'; return }
  busy.value = true; error.value = ''; message.value = ''
  try {
    const fd = new FormData()
    fd.append('audio', file.value)
    fd.append('name', profileName.value || '我的声色')
    const res: any = await api.uploadVoice(fd)
    await store.fetchProfiles()
    store.activeProfile = res.profile
    message.value = '声色分析完成，已生成你的声音档案'
    emit('selected', res.profile)
  } catch (e: any) { error.value = e.message }
  finally { busy.value = false }
}

async function doTest() {
  if (hits.value.length < 2) { error.value = '请至少点亮 2 个你能唱到的音符'; return }
  busy.value = true; error.value = ''; message.value = ''
  try {
    const res: any = await api.rangeTest({
      hits: hits.value,
      name: profileName.value || '音域测试',
      brightness: 0.5,
    })
    await store.fetchProfiles()
    store.activeProfile = res.profile
    message.value = '音域测试完成'
    emit('selected', res.profile)
  } catch (e: any) { error.value = e.message }
  finally { busy.value = false }
}

function selectProfile(p: VoiceProfile) {
  store.activeProfile = p
  emit('selected', p)
}

onMounted(() => { store.fetchProfiles().catch(() => {}) })
</script>

<template>
  <div class="panel">
    <h3 class="panel-title"><span class="num">1</span> 声音输入 · 认识你的声线</h3>
    <p class="panel-desc">上传一段清唱/哼唱 WAV，或做一个音域测试，系统将分析你的音域与音色。</p>

    <div class="tabs">
      <button :class="{ active: tab === 'upload' }" @click="tab = 'upload'">🎤 上传声色</button>
      <button :class="{ active: tab === 'test' }" @click="tab = 'test'">🎹 音域测试</button>
    </div>

    <template v-if="tab === 'upload'">
      <label class="field">
        <span>档案名称</span>
        <input v-model="profileName" placeholder="例如：我的清唱" />
      </label>
      <label class="field">
        <span>选择 WAV 音频（建议 10-30 秒清唱，避免伴奏）</span>
        <input type="file" accept=".wav,.wave,audio/wav" @change="onFileChange" />
      </label>
      <div class="hint" v-if="file">已选择：{{ file.name }} · {{ (file.size / 1024 / 1024).toFixed(2) }} MB</div>
      <button class="btn btn-primary" style="margin-top:14px" :disabled="busy || !file" @click="doUpload">
        <span v-if="busy" class="spinner"></span>{{ busy ? '分析中…' : '分析我的声色' }}
      </button>
    </template>

    <template v-else>
      <p class="hint" style="margin-bottom:8px">
        点击下方琴键试听，点亮所有你能舒适唱到的音（点击即播放该音高）。建议从低到高逐个尝试。
      </p>
      <div class="piano">
        <button
          v-for="m in testRange" :key="m"
          class="piano-key" :class="{ hit: hits.includes(m) }"
          @click="toggleHit(m)"
        >
          <span class="note">{{ midiName(m) }}</span>
          <span class="hz">{{ Math.round(midiFreq(m)) }}Hz</span>
        </button>
      </div>
      <div class="hint">已点亮 {{ hits.length }} 个音：
        <template v-if="hits.length">{{ midiName(hits[0]) }} ~ {{ midiName(hits[hits.length - 1]) }}</template>
      </div>
      <button class="btn btn-primary" style="margin-top:14px" :disabled="busy || hits.length < 2" @click="doTest">
        <span v-if="busy" class="spinner"></span>{{ busy ? '分析中…' : '生成音域档案' }}
      </button>
    </template>

    <div v-if="error" class="alert error">{{ error }}</div>
    <div v-if="message" class="alert success">{{ message }}</div>

    <div v-if="store.profiles.length" style="margin-top:20px;border-top:1px solid var(--line);padding-top:16px">
      <div class="panel-desc" style="margin-bottom:10px">已有声音档案（点击选用）：</div>
      <div class="tag-row">
        <span
          v-for="p in store.profiles" :key="p.id" class="tag"
          :class="{ active: store.activeProfile?.id === p.id }"
          @click="selectProfile(p)"
          :title="`${p.voice_type} · ${p.min_midi}-${p.max_midi}`"
        >
          {{ p.name }} · {{ p.voice_type }}
        </span>
      </div>
    </div>
  </div>
</template>
