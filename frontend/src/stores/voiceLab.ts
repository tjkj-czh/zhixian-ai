/**
 * 声音实验室业务状态（原型 zx* 函数群的响应式移植，P0-08）。
 *
 * 覆盖：声音画像列表 / 上传分析 / 音域测试提交 / 删除 / 曲风推荐。
 * 接口契约与原型一致：/voice/profiles、/voice/upload、/voice/range-test、
 * /voice/profiles/{id}/recommend?topic=...；错误文案逐字保留。
 */
import { ref } from 'vue'
import { ApiError, http } from '../api/http'
import { getToken } from '../api/session'
import { dialog, toast } from './ui'
import type { VoiceProfile } from '../types'

/* ===== 引擎常量（逐字一致） ===== */
export const ZX_TEST_NOTES: Array<[number, string]> = [
  [48, 'C3'], [50, 'D3'], [52, 'E3'], [53, 'F3'], [55, 'G3'], [57, 'A3'],
  [59, 'B3'], [60, 'C4'], [62, 'D4'], [64, 'E4'], [65, 'F4'], [67, 'G4'],
]
const ZX_NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
const ZX_PROFILE_KEY = 'zx-active-profile'

export const zxNoteName = (m: number | string) => {
  const i = Math.round(Number(m) || 0)
  return ZX_NOTE_NAMES[((i % 12) + 12) % 12] + (Math.floor(i / 12) - 1)
}

/* ===== 状态 ===== */
export const zxProfiles = ref<VoiceProfile[]>([])
export const zxVoiceBusy = ref('')
export const zxVoiceErr = ref('')
export const zxVoiceProgress = ref(0)
export const zxVoicesLoaded = ref(false)
export const zxRangeHits = ref<number[]>([])
export const testIndex = ref(0)
export const zxRecoData = ref<Record<string, any> | null>(null)
export const zxRecoProfile = ref('')
export const zxRecoTopic = ref('思乡')

export function zxActiveVoice(): VoiceProfile | null {
  let id = ''
  try { id = localStorage.getItem(ZX_PROFILE_KEY) || '' } catch { /* ignore */ }
  return zxProfiles.value.find((p) => p.id === id) || zxProfiles.value[0] || null
}

export function zxSetActiveVoice(id: string) {
  try { localStorage.setItem(ZX_PROFILE_KEY, id) } catch { /* ignore */ }
  zxRecoData.value = null
  zxRecoProfile.value = ''
}

/** 原型 zxUploadXhr：带进度的 FormData 上传（后端返回 token 过期时统一清理会话） */
function zxUploadXhr(path: string, file: File, name: string, onProgress?: (p: number) => void): Promise<any> {
  return new Promise((resolve, reject) => {
    const fd = new FormData()
    fd.append('audio', file, file.name || 'voice.wav')
    fd.append('name', name || '我的声色')
    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/api/v1' + path, true)
    const tk = getToken()
    if (tk) xhr.setRequestHeader('Authorization', 'Bearer ' + tk)
    xhr.upload.onprogress = (e) => { if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100)) }
    xhr.onerror = () => reject(new ApiError('网络异常，请确认后端服务已启动', 0))
    xhr.onload = () => {
      let d: any = null
      try { d = JSON.parse(xhr.responseText) } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) { resolve(d || {}); return }
      let msg = d && (d.detail || d.message)
      if (Array.isArray(msg)) msg = msg[0] && (msg[0].msg || msg[0].detail)
      reject(new ApiError((typeof msg === 'string' && msg) || '上传失败（' + xhr.status + '）', xhr.status))
    }
    xhr.send(fd)
  })
}

function zxFileDuration(file: File): Promise<number> {
  return new Promise((res, rej) => {
    const u = URL.createObjectURL(file)
    const a = new Audio()
    a.preload = 'metadata'
    a.onloadedmetadata = () => { const d = a.duration; URL.revokeObjectURL(u); res(isFinite(d) ? d : 0) }
    a.onerror = () => { URL.revokeObjectURL(u); rej(new Error('浏览器无法解码该音频')) }
    a.src = u
  })
}

/** 读取画像列表（原型 zxLoadVoices） */
export async function zxLoadVoices(force = false) {
  if (!zxVoicesLoaded.value && zxProfiles.value.length && !force) return
  if (zxVoicesLoaded.value && !force) return
  if (zxVoiceBusy.value) return
  zxVoiceBusy.value = '正在读取声音画像…'
  try {
    const { data } = await http.get('/voice/profiles')
    zxProfiles.value = Array.isArray(data?.profiles) ? data.profiles : []
    zxVoiceBusy.value = ''
    zxVoiceErr.value = ''
  } catch (e) {
    zxVoiceBusy.value = ''
    zxVoiceErr.value = (e as ApiError).message || '读取声音画像失败'
  }
  zxVoicesLoaded.value = true
}

/** 上传声音样本并分析（原型 zxUploadVoice，校验文案逐字一致） */
export async function zxUploadVoice(file: File | null) {
  if (!file) return
  zxVoiceErr.value = ''
  zxVoiceProgress.value = 0
  const nm = String(file.name || '')
  if (!/\.wav$/i.test(nm)) {
    zxVoiceErr.value = '目前仅支持 WAV 格式。请先将音频转成 .wav（或直接用网页录音，系统会自动转换）'
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    zxVoiceErr.value = '文件超过 20MB 上限，请截取 30–60 秒片段后重试'
    return
  }
  let dur = 0
  try { dur = await zxFileDuration(file) } catch {
    zxVoiceErr.value = '浏览器无法解码该 WAV，请确认文件未损坏'
    return
  }
  if (dur && dur < 1) {
    zxVoiceErr.value = '音频太短（' + dur.toFixed(1) + ' 秒），请上传至少 3 秒的清唱'
    return
  }
  zxVoiceProgress.value = 1
  zxVoiceBusy.value = '正在上传并分析声音…'
  try {
    const d = await zxUploadXhr('/voice/upload', file, nm.replace(/\.[^.]+$/, '') || '我的声色', (p) => {
      zxVoiceProgress.value = p
    })
    const p = d && d.profile
    if (!p) throw new ApiError('后端未返回声音画像', 500)
    zxProfiles.value = [p, ...zxProfiles.value.filter((x) => x.id !== p.id)]
    zxSetActiveVoice(p.id)
    zxVoicesLoaded.value = true
    zxVoiceBusy.value = ''
    zxVoiceProgress.value = 0
    zxVoiceErr.value = ''
    toast('声音画像已建立：' + (p.voice_type || '分析完成'))
    location.hash = 'report'
  } catch (e) {
    zxVoiceBusy.value = ''
    zxVoiceProgress.value = 0
    zxVoiceErr.value = (e as ApiError).message || '上传失败'
  }
}

/** 录音 Blob → WAV（原型 zxToWav，AudioWorklet 兼容路径前的保底转码） */
export async function zxToWav(blob: Blob): Promise<Blob> {
  const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext
  if (!Ctx) throw new Error('浏览器不支持音频转码')
  const ctx: AudioContext = new Ctx()
  let buf: AudioBuffer
  try { buf = await ctx.decodeAudioData(await blob.arrayBuffer()) } finally { try { ctx.close() } catch { /* ignore */ } }
  const len = buf.length, sr = buf.sampleRate, ch = buf.numberOfChannels
  const mix = new Float32Array(len)
  if (ch === 1) mix.set(buf.getChannelData(0))
  else {
    const a = buf.getChannelData(0), b = buf.getChannelData(1)
    for (let i = 0; i < len; i++) mix[i] = (a[i] + b[i]) / 2
  }
  const view = new DataView(new ArrayBuffer(44 + len * 2))
  const wr = (o: number, s: string) => { for (let i = 0; i < s.length; i++) view.setUint8(o + i, s.charCodeAt(i)) }
  wr(0, 'RIFF'); view.setUint32(4, 36 + len * 2, true); wr(8, 'WAVE'); wr(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
  view.setUint32(24, sr, true); view.setUint32(28, sr * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true)
  wr(36, 'data'); view.setUint32(40, len * 2, true)
  let o = 44
  for (let i = 0; i < len; i++) {
    const s = Math.max(-1, Math.min(1, mix[i]))
    view.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    o += 2
  }
  return new Blob([view.buffer], { type: 'audio/wav' })
}

/** 提交音域测试（原型 zxSubmitRange） */
export async function zxSubmitRange() {
  if (zxRangeHits.value.length < 2) {
    zxVoiceErr.value = '至少记录 2 个能稳定演唱的音高，再提交'
    return
  }
  zxVoiceErr.value = ''
  zxVoiceBusy.value = '正在生成声音画像…'
  try {
    const { data } = await http.post('/voice/range-test', { name: '音域测试', hits: zxRangeHits.value.slice(), brightness: 0.5 })
    const p = data && data.profile
    if (!p) throw new ApiError('后端未返回声音画像', 500)
    zxProfiles.value = [p, ...zxProfiles.value.filter((x) => x.id !== p.id)]
    zxSetActiveVoice(p.id)
    zxVoicesLoaded.value = true
    zxVoiceBusy.value = ''
    toast('音域测试已保存：' + p.voice_type + '（' + zxNoteName(p.min_midi) + '–' + zxNoteName(p.max_midi) + '）')
    location.hash = 'report'
  } catch (e) {
    zxVoiceBusy.value = ''
    zxVoiceErr.value = (e as ApiError).message || '提交失败'
  }
}

/** 计算曲风推荐（原型 zxLoadReco） */
export async function zxLoadReco() {
  const p = zxActiveVoice()
  if (!p || zxVoiceBusy.value) return
  zxRecoProfile.value = p.id
  zxVoiceBusy.value = '正在按你的音域计算推荐…'
  try {
    const { data } = await http.get('/voice/profiles/' + encodeURIComponent(p.id) + '/recommend', { params: { topic: zxRecoTopic.value || '思乡' } })
    zxRecoData.value = data
    zxVoiceBusy.value = ''
    zxVoiceErr.value = ''
  } catch (e) {
    zxVoiceBusy.value = ''
    zxVoiceErr.value = (e as ApiError).message || '推荐计算失败'
    zxRecoData.value = null
  }
}

/** 删除声音画像：先确认（原型 zxDeleteVoice），确认后真删（zxDeleteVoiceConfirmed） */
export function zxDeleteVoice(id: string) {
  const p = zxProfiles.value.find((x) => x.id === id)
  dialog('删除声音画像',
    `<p>将删除「${p?.name || '该画像'}」及其样本记录，删除后无法恢复。</p>` +
    `<p><small>已生成的作品不受影响。</small></p><br>` +
    `<button class="primary" data-action="voice-del-ok:${id}"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>确认删除</button> ` +
    `<button class="ghost" data-action="close"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>`)
}

export async function zxDeleteVoiceConfirmed(id: string) {
  try {
    await http.delete('/voice/profiles/' + encodeURIComponent(id))
    zxProfiles.value = zxProfiles.value.filter((x) => x.id !== id)
    let cur = ''
    try { cur = localStorage.getItem(ZX_PROFILE_KEY) || '' } catch { /* ignore */ }
    if (cur === id || !zxProfiles.value.find((x) => x.id === cur)) {
      if (zxProfiles.value[0]) zxSetActiveVoice(zxProfiles.value[0].id)
      else { try { localStorage.removeItem(ZX_PROFILE_KEY) } catch { /* ignore */ } }
    }
    zxRecoData.value = null
    zxRecoProfile.value = ''
    try {
      const dlg = document.getElementById('dialog') as HTMLDialogElement | null
      if (dlg && dlg.open) dlg.close()
    } catch { /* ignore */ }
    toast('声音画像已删除')
  } catch (e) {
    toast((e as ApiError).message || '删除失败')
  }
}

/** 选择本地 WAV 文件（原型 zxVoicePickFile） */
export function zxVoicePickFile() {
  let f = document.getElementById('zxVoiceFile') as HTMLInputElement | null
  if (!f) {
    f = document.createElement('input')
    f.type = 'file'
    f.id = 'zxVoiceFile'
    f.accept = '.wav,audio/wav,audio/x-wav'
    f.hidden = true
    document.body.append(f)
    f.addEventListener('change', () => {
      const file = f!.files && f!.files[0]
      f!.value = ''
      if (file) void zxUploadVoice(file)
    })
  }
  f.click()
}

/* ===== 参考音与网页录音（原型 tone() / record()，P0-08/P0-13 生命周期管理） ===== */
let audioCtx: AudioContext | null = null
let recording: MediaRecorder | null = null
let recChunks: Blob[] = []
let recStream: MediaStream | null = null

/** 钢琴参考音（原型 tone）：正弦波 0.82s 衰减 */
export function tone(midi: number) {
  try {
    audioCtx ??= new (window.AudioContext || (window as any).webkitAudioContext)()
    void audioCtx.resume()
    const o = audioCtx.createOscillator()
    const g = audioCtx.createGain()
    o.type = 'sine'
    o.frequency.value = 440 * Math.pow(2, (midi - 69) / 12)
    g.gain.setValueAtTime(0.13, audioCtx.currentTime)
    g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.8)
    o.connect(g); g.connect(audioCtx.destination)
    o.start(); o.stop(audioCtx.currentTime + 0.82)
  } catch {
    toast('当前浏览器不支持音频参考音。')
  }
}

/** 网页录音（原型 record）：开始 / 结束复用同一入口，结束后转 WAV 并上传分析 */
export async function record() {
  if (recording && recording.state === 'recording') {
    recording.stop()
    toast('录音已结束')
    return
  }
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    toast('当前浏览器不支持网页录音，请改用上传 WAV')
    return
  }
  let stream: MediaStream
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }) }
  catch { toast('无法访问麦克风，请检查浏览器权限或改用上传'); return }
  recChunks = []
  recStream = stream
  recording = new MediaRecorder(stream)
  recording.ondataavailable = (e) => { if (e.data && e.data.size) recChunks.push(e.data) }
  recording.onstop = async () => {
    // 资源释放（P0-13）：麦克风轨道必须立刻归还
    stream.getTracks().forEach((t) => t.stop())
    recStream = null
    try {
      const dlg = document.getElementById('dialog') as HTMLDialogElement | null
      if (dlg && dlg.open) dlg.close()
    } catch { /* ignore */ }
    const blob = new Blob(recChunks, { type: (recording && recording.mimeType) || 'audio/webm' })
    recording = null
    if (blob.size < 2048) { toast('录音过短，请至少唱 3 秒'); return }
    zxVoiceBusy.value = '正在把录音转换成 WAV…'
    zxVoiceErr.value = ''
    zxVoiceProgress.value = 0
    let wav: Blob
    try { wav = await zxToWav(blob) }
    catch {
      zxVoiceBusy.value = ''
      toast('录音转码失败，请改用上传 WAV 文件')
      return
    }
    const stamp = new Date().toTimeString().slice(0, 8).replace(/:/g, '')
    const file = new File([wav], '录音-' + stamp + '.wav', { type: 'audio/wav' })
    await zxUploadVoice(file)
  }
  recording.start()
  dialog('正在录音', '<p>请进行一段舒适音区的清唱，建议 10–100 秒。</p><p><small>录音仅用于生成声音画像，不会用于模型训练或声音克隆。</small></p><br><button class="primary" data-action="stop-record"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3ZM5 11a7 7 0 0 0 14 0M12 18v3"/></svg>停止录音</button>')
}

/** 组件卸载等场景的安全回收（P0-13） */
export function disposeVoiceResources() {
  if (recording && recording.state === 'recording') {
    try { recording.stop() } catch { /* ignore */ }
  }
  recording = null
  recChunks = []
  recStream?.getTracks().forEach((t) => t.stop())
  recStream = null
}
