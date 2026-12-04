import { ref } from 'vue'
import { isCurrent, onSessionReset, snapshot } from '../api/session'
import { tracks, lengths, np } from './catalog'
import { toast } from './ui'

/**
 * 播放器状态（原引擎 audio + song/playing/position/playerOpen/localAudio 的响应式化）。
 * 行为与原型逐字一致；UI 更新由 Vue 响应式完成，不再手工 innerHTML。
 */
export const song = ref(0)
export const playing = ref(false)
export const playerOpen = ref(false)
export const position = ref(0)
export const duration = ref<number | null>(null)
export const volume = ref(100) // 原型 audio.volume 默认 1 → 滑块值 100
export const localAudio = ref<{ name: string; url: string } | null>(null)

export const curLen = () => np.value && np.value.len ? np.value.len : lengths[song.value]

const audio = new Audio()
audio.preload = 'metadata'

function syncFromAudio() {
  position.value = audio.currentTime || 0
  duration.value = Number.isFinite(audio.duration) ? audio.duration : null
}
audio.addEventListener('timeupdate', syncFromAudio)
audio.addEventListener('loadedmetadata', syncFromAudio)
audio.addEventListener('ended', () => {
  playing.value = false
  playerOpen.value = false
  position.value = 0
})

export function seek(t: number) {
  position.value = t
  if (Number.isFinite(audio.duration)) audio.currentTime = Math.min(t, audio.duration)
}
export function setVolume(v: number) {
  volume.value = v
  audio.volume = v / 100
}

export function dismissPlayer() {
  audio.pause()
  if (Number.isFinite(audio.duration)) audio.currentTime = 0
  playing.value = false
  playerOpen.value = false
  position.value = 0
}

export function setAudio(file: File) {
  audio.pause()
  playing.value = false
  playerOpen.value = false
  position.value = 0
  if (localAudio.value) URL.revokeObjectURL(localAudio.value.url)
  localAudio.value = { name: file.name, url: URL.createObjectURL(file) }
  audio.src = localAudio.value.url
  toast('已载入本地音频；点击播放试听后显示底部播放器。')
}

export async function toggle() {
  if (!localAudio.value) {
    toast('示例歌曲尚无音频。请到声音测评上传本地文件后试听。')
    return
  }
  if (playing.value) {
    audio.pause()
    playing.value = false
    return
  }
  const session = snapshot()
  const source = localAudio.value
  try {
    await audio.play()
    if (!isCurrent(session) || localAudio.value !== source) return
    playing.value = true
    playerOpen.value = true
  } catch {
    if (!isCurrent(session) || localAudio.value !== source) return
    playing.value = false
    playerOpen.value = false
    toast('浏览器无法播放该音频格式。')
  }
}

export function restart() {
  audio.currentTime = 0
  position.value = 0
}

export const loop = ref(false)
export function repeatToggle() {
  audio.loop = !audio.loop
  loop.value = audio.loop
  toast(audio.loop ? '已开启单曲循环' : '已关闭单曲循环')
}

export function prevTrack() {
  np.value = null
  song.value = (song.value + tracks.length - 1) % tracks.length
}
export function nextTrack() {
  np.value = null
  song.value = (song.value + 1) % tracks.length
}

/** 参考音（原型 tone()，WebAudio，纯浏览器 API 封装） */
let audioCtx: AudioContext | null = null
export function tone(midi: number) {
  try {
    audioCtx ??= new (window.AudioContext || (window as any).webkitAudioContext)()
    audioCtx.resume()
    const o = audioCtx.createOscillator(), g = audioCtx.createGain()
    o.type = 'sine'
    o.frequency.value = 440 * Math.pow(2, (midi - 69) / 12)
    g.gain.setValueAtTime(0.13, audioCtx.currentTime)
    g.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.8)
    o.connect(g)
    g.connect(audioCtx.destination)
    o.start()
    o.stop(audioCtx.currentTime + 0.82)
  } catch {
    toast('当前浏览器不支持音频参考音。')
  }
}

export function resetPlayer() {
  dismissPlayer()
  audio.removeAttribute('src')
  audio.load()
  if (localAudio.value) URL.revokeObjectURL(localAudio.value.url)
  localAudio.value = null
  duration.value = null
  song.value = 0
  loop.value = false
  audio.loop = false
}
onSessionReset(resetPlayer)
