import { ref } from 'vue'
import { ApiError, http } from '../api/http'
import { isCurrent, onSessionReset, snapshot } from '../api/session'
import { setAudio } from './player'
import { toast } from './ui'
import type { CreationHandoff, VoiceProfile } from '../types'

const names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
export function zxNoteName(midi: number) {
  const note = Math.round(midi)
  return names[((note % 12) + 12) % 12] + (Math.floor(note / 12) - 1)
}
export const keyMidi = (i: number) => 36 + 12 * Math.floor(i / 7) + [0, 2, 4, 5, 7, 9, 11][i % 7]

export const zxProfiles = ref<VoiceProfile[]>([])
export const zxVoiceBusy = ref('')
export const zxVoiceErr = ref('')
export const zxVoiceProgress = ref(0)
export const zxVoicesLoaded = ref(false)
export const zxRecoData = ref<{
  handoff: CreationHandoff
  recommendations: Array<{ style: string; rule_fit_score: number; basis: string[]; mood: string; bpm: number; description: string }>
  voice_summary: { voice_type?: string; range?: string }
  key_suggestion: { key?: string; mode?: string }
  advice?: string
  catalog_note?: string
} | null>(null)
export const zxRecoProfile = ref('')
export const zxRecoTopic = ref('思乡')
export const deletingProfile = ref<VoiceProfile | null>(null)
const activeId = ref('')
let routeResources = new AbortController()
let pending = new AbortController()

export function zxActiveVoice() {
  return zxProfiles.value.find((profile) => profile.id === activeId.value) ?? zxProfiles.value[0] ?? null
}

export function zxSetActiveVoice(id: string) {
  activeId.value = id
  zxRecoData.value = null
  zxRecoProfile.value = ''
}

interface VoiceConfig {
  max_upload_mb: number
  min_seconds: number
  max_seconds: number
  sample_rate_hz: number
  thresholds: { min_confidence: number; min_duration_seconds: number; deviation_tolerance_cents: number }
  engines: { client: string }
}
export const voiceConfig = ref<VoiceConfig | null>(null)
let configRequest: Promise<VoiceConfig> | undefined
export function loadVoiceConfig() {
  if (voiceConfig.value) return Promise.resolve(voiceConfig.value)
  configRequest ??= http.get<VoiceConfig>('/voice/config').then(({ data }) => {
    voiceConfig.value = data
    return data
  }).finally(() => { configRequest = undefined })
  return configRequest
}

export function voiceScope() {
  const session = snapshot()
  const signal = routeResources.signal
  return { signal, current: () => !signal.aborted && Boolean(session.sessionId) && isCurrent(session) }
}

export function disposeVoiceResources() {
  routeResources.abort()
  routeResources = new AbortController()
}

export function resetVoiceLab() {
  disposeVoiceResources()
  pending.abort()
  pending = new AbortController()
  zxProfiles.value = []
  zxVoiceBusy.value = ''
  zxVoiceErr.value = ''
  zxVoiceProgress.value = 0
  zxVoicesLoaded.value = false
  zxSetActiveVoice('')
  zxRecoTopic.value = '思乡'
  deletingProfile.value = null
}
onSessionReset(resetVoiceLab)

function acceptProfile(profile: VoiceProfile) {
  zxProfiles.value = [profile, ...zxProfiles.value.filter((x) => x.id !== profile.id)]
  zxSetActiveVoice(profile.id)
  location.hash = 'report'
}

export async function zxLoadVoices(force = false) {
  if (zxVoiceBusy.value || (zxVoicesLoaded.value && !force)) return
  const session = snapshot()
  zxVoiceBusy.value = '正在读取声音画像…'
  zxVoiceErr.value = ''
  try {
    const { data } = await http.get<{ profiles: VoiceProfile[] }>('/voice/profiles', { signal: pending.signal })
    if (!isCurrent(session)) return
    zxProfiles.value = data.profiles
    zxVoicesLoaded.value = true
  } catch (error) {
    if (isCurrent(session)) zxVoiceErr.value = (error as Error).message
  } finally {
    if (isCurrent(session)) zxVoiceBusy.value = ''
  }
}

function fileDuration(file: File, signal: AbortSignal) {
  return new Promise<number>((resolve, reject) => {
    signal.throwIfAborted()
    const url = URL.createObjectURL(file)
    const audio = new Audio()
    const cleanup = () => {
      clearTimeout(timer)
      signal.removeEventListener('abort', cancel)
      audio.onloadedmetadata = null
      audio.onerror = null
      audio.removeAttribute('src')
      audio.load()
      URL.revokeObjectURL(url)
    }
    const cancel = () => { cleanup(); reject(new Error('已取消音频读取')) }
    const timer = window.setTimeout(cancel, 10000)
    signal.addEventListener('abort', cancel, { once: true })
    audio.onloadedmetadata = () => { const duration = audio.duration; cleanup(); resolve(duration) }
    audio.onerror = () => { cleanup(); reject(new Error('浏览器无法解码该 WAV，请确认文件未损坏')) }
    audio.preload = 'metadata'
    audio.src = url
  })
}

export async function zxUploadVoice(file?: File | null, scope = voiceScope()) {
  if (!file || !scope.current() || zxVoiceBusy.value) return
  zxVoiceBusy.value = '正在检查音频…'
  zxVoiceErr.value = ''
  const session = snapshot()
  try {
    const config = await loadVoiceConfig()
    if (!scope.current()) return
    if (!/\.wav$/i.test(file.name)) throw new Error('请选择 WAV 文件')
    if (file.size > config.max_upload_mb * 1024 ** 2) throw new Error('文件超过 ' + config.max_upload_mb + ' MB 上限')
    const duration = await fileDuration(file, scope.signal)
    if (!scope.current()) return
    if (!Number.isFinite(duration) || duration < config.min_seconds || duration > config.max_seconds) {
      throw new Error('音频时长须为 ' + config.min_seconds + '–' + config.max_seconds + ' 秒')
    }
    const body = new FormData()
    body.append('audio', file)
    body.append('name', file.name.replace(/\.wav$/i, '').slice(0, 120) || '我的声色')
    zxVoiceBusy.value = '正在上传并分析声音…'
    const { data } = await http.post<{ profile: VoiceProfile }>('/voice/upload', body, {
      signal: scope.signal, timeout: 60000,
      onUploadProgress: ({ progress }) => {
        if (scope.current()) zxVoiceProgress.value = Math.round((progress ?? 0) * 100)
      },
    })
    if (scope.current()) {
      setAudio(file)
      acceptProfile(data.profile)
    }
  } catch (error) {
    if (scope.current()) zxVoiceErr.value = (error as Error).message
  } finally {
    if (isCurrent(session)) {
      zxVoiceBusy.value = ''
      zxVoiceProgress.value = 0
    }
  }
}

export interface RangeHit {
  midi: number
  confidence: number
  duration: number
  deviation_cents: number
}
export async function zxSubmitRange(payload:
  | { mode: 'manual_assessment'; notes: number[] }
  | { mode: 'live_pitch_test'; hits: RangeHit[]; engine_version: string }) {
  const scope = voiceScope()
  if (!scope.current() || zxVoiceBusy.value) return
  const session = snapshot()
  zxVoiceBusy.value = '正在生成声音画像…'
  zxVoiceErr.value = ''
  try {
    const { data } = await http.post<{ profile: VoiceProfile }>('/voice/range-test', { name: '音域测试', ...payload },
      { signal: scope.signal })
    if (scope.current()) acceptProfile(data.profile)
  } catch (error) {
    if (scope.current()) zxVoiceErr.value = (error as Error).message
  } finally {
    if (isCurrent(session)) zxVoiceBusy.value = ''
  }
}

export async function zxLoadReco() {
  const profile = zxActiveVoice()
  if (!profile || zxVoiceBusy.value) return
  const session = snapshot()
  const topic = zxRecoTopic.value
  zxRecoProfile.value = profile.id
  zxVoiceBusy.value = '正在按你的音域计算推荐…'
  zxVoiceErr.value = ''
  try {
    const { data } = await http.get('/voice/profiles/' + encodeURIComponent(profile.id) + '/recommend', {
      params: { topic }, signal: pending.signal,
    })
    if (isCurrent(session) && zxActiveVoice()?.id === profile.id && zxRecoTopic.value === topic) zxRecoData.value = data
  } catch (error) {
    if (isCurrent(session)) zxVoiceErr.value = (error as Error).message
  } finally {
    if (isCurrent(session)) zxVoiceBusy.value = ''
  }
}

export async function zxDeleteVoiceConfirmed(id: string) {
  const session = snapshot()
  try {
    await http.delete('/voice/profiles/' + encodeURIComponent(id), { signal: pending.signal })
    if (!isCurrent(session)) return
    zxProfiles.value = zxProfiles.value.filter((profile) => profile.id !== id)
    zxSetActiveVoice(zxActiveVoice()?.id ?? '')
    toast('声音画像已删除')
  } catch (error) {
    if (isCurrent(session)) toast((error as ApiError).message)
  }
}

export function zxVoicePickFile() {
  const scope = voiceScope()
  if (!scope.current()) return
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.wav,audio/wav,audio/x-wav'
  input.addEventListener('change', () => void zxUploadVoice(input.files?.[0], scope), { once: true, signal: scope.signal })
  input.click()
}
