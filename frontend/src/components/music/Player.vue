<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useStore } from '../../stores'
import ZxIcon from '../common/ZxIcon.vue'

const store = useStore()

const DEFAULT_TRACK = {
  id: 'demo-shanhe',
  title: '山水知音',
  subtitle: '知弦AI · 新国风 · 抒情',
  cover: '/assets/art-album-main.png',
  url: '',
}

const track = computed(() => store.player || DEFAULT_TRACK)
const isDemo = computed(() => !store.player)

const audio = ref<HTMLAudioElement | null>(null)
const current = ref(87)
const duration = ref(272)
const volume = ref(72)
const shuffleOn = ref(false)
const repeatOn = ref(false)
const liked = ref(false)

/* 稳定伪随机波形：60 根，形状贴近设计稿的音频波形 */
const bars = computed(() => {
  const out: number[] = []
  for (let i = 0; i < 68; i++) {
    const base = Math.sin(i * 0.42) * 0.32 + Math.sin(i * 0.13 + 1.1) * 0.26
    const noise = ((i * 37) % 17) / 17 - 0.5
    const env = 0.45 + 0.55 * Math.sin((i / 68) * Math.PI)
    out.push(Math.max(16, Math.min(100, (base + noise * 0.5 + 0.55) * 100 * env + 14)))
  }
  return out
})

const ratio = computed(() => (duration.value ? Math.min(1, current.value / duration.value) : 0))

function fmt(s: number) {
  const m = Math.floor(s / 60)
  const r = Math.floor(s % 60)
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

let timer: number | null = null
function startTimer() {
  stopTimer()
  timer = window.setInterval(() => {
    if (store.playing && !audio.value) {
      current.value = current.value >= duration.value ? 0 : current.value + 1
    }
  }, 1000)
}
function stopTimer() {
  if (timer !== null) { clearInterval(timer); timer = null }
}

function toggle() {
  if (isDemo.value) {
    store.playing = !store.playing
    startTimer()
    return
  }
  const a = audio.value
  if (!a) return
  if (a.paused) { a.play().catch(() => {}); store.playing = true }
  else { a.pause(); store.playing = false }
}

function onTime() {
  if (audio.value) current.value = audio.value.currentTime
}
function onMeta() {
  if (audio.value && isFinite(audio.value.duration)) duration.value = audio.value.duration
}
function seek(e: MouseEvent) {
  const el = e.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  const p = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
  current.value = Math.round(p * duration.value)
  if (audio.value) audio.value.currentTime = current.value
}
function setVolume(e: MouseEvent) {
  const el = e.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  volume.value = Math.round(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) * 100)
  if (audio.value) audio.value.volume = volume.value / 100
}

watch(() => store.player, () => {
  current.value = 0
  duration.value = 272
  store.playing = true
  startTimer()
  if (audio.value) {
    audio.value.load()
    audio.value.play().catch(() => {})
  }
})
onBeforeUnmount(stopTimer)
startTimer()
</script>

<template>
  <footer class="zx-player">
    <audio
      v-if="!isDemo" ref="audio" :src="track.url"
      @timeupdate="onTime" @loadedmetadata="onMeta" @ended="store.playing = false"
    />

    <!-- 左：曲目信息 -->
    <div class="p-left">
      <div class="p-cover" :style="track.cover ? { backgroundImage: `url(${track.cover})` } : {}">
        <span v-if="!track.cover">♪</span>
      </div>
      <div class="p-meta">
        <b>{{ track.title }}</b>
        <span>{{ track.subtitle || '知弦AI' }}</span>
      </div>
      <button class="p-mini" :class="{ on: liked }" title="喜欢" @click="liked = !liked">
        <ZxIcon name="heart" :size="15" />
      </button>
      <button class="p-mini" title="更多"><ZxIcon name="more" :size="15" /></button>
    </div>

    <!-- 中：控制 -->
    <div class="p-controls">
      <button class="p-btn" :class="{ on: shuffleOn }" title="随机播放" @click="shuffleOn = !shuffleOn">
        <ZxIcon name="shuffle" :size="16" />
      </button>
      <button class="p-btn" title="上一首"><ZxIcon name="prev" :size="15" /></button>
      <button class="p-play" title="播放 / 暂停" @click="toggle">
        <ZxIcon :name="store.playing ? 'pause' : 'play'" :size="17" />
      </button>
      <button class="p-btn" title="下一首"><ZxIcon name="next" :size="15" /></button>
      <button class="p-btn" :class="{ on: repeatOn }" title="循环" @click="repeatOn = !repeatOn">
        <ZxIcon name="repeat" :size="16" />
      </button>
    </div>

    <!-- 中右：波形进度 -->
    <div class="p-wave">
      <span class="p-time">{{ fmt(current) }}</span>
      <div class="wave" @click="seek">
        <i
          v-for="(h, i) in bars" :key="i"
          :style="{ height: h + '%', background: i / bars.length <= ratio ? 'linear-gradient(180deg,#EBD8A9,#C9A15B)' : 'rgba(233,242,240,.24)' }"
        />
      </div>
      <span class="p-time">{{ fmt(duration) }}</span>
    </div>

    <!-- 右：音量 / 列表 / 全屏 -->
    <div class="p-right">
      <button class="p-mini" title="音量"><ZxIcon name="volume" :size="16" /></button>
      <div class="vol" @click="setVolume">
        <i :style="{ width: volume + '%' }" />
      </div>
      <button class="p-mini" title="播放列表"><ZxIcon name="list" :size="16" /></button>
      <button class="p-mini" title="全屏"><ZxIcon name="expand" :size="15" /></button>
    </div>
  </footer>
</template>

<style scoped>
.zx-player {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 60;
  height: var(--zx-player-h);
  display: flex; align-items: center; gap: 16px;
  padding: 0 20px;
  background: linear-gradient(180deg, rgba(12, 58, 68, .97), rgba(6, 36, 44, .99));
  border-top: 1px solid rgba(201, 161, 91, .3);
  backdrop-filter: blur(14px);
  color: var(--zx-deep-text);
  box-shadow: 0 -8px 28px rgba(0, 0, 0, .28);
}
.zx-player::before {
  content: ''; position: absolute; left: 0; right: 0; top: 0; height: 1px;
  background: linear-gradient(90deg, transparent, rgba(201, 161, 91, .7), transparent);
}

/* 左 */
.p-left { display: flex; align-items: center; gap: 9px; width: 268px; flex: none; }
.p-cover {
  width: 46px; height: 46px; border-radius: 6px; flex: none;
  background-color: rgba(255, 255, 255, .08);
  background-size: cover; background-position: center;
  display: grid; place-items: center; color: var(--zx-gold-3); font-size: 17px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, .3);
}
.p-meta { min-width: 0; flex: 1; }
.p-meta b {
  display: block; font-size: 13px; font-weight: 600; color: #F2F7F5;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.p-meta span {
  display: block; font-size: 11px; color: var(--zx-deep-text-3); margin-top: 2px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.p-mini {
  width: 26px; height: 26px; border: 0; border-radius: 50%; background: none;
  color: var(--zx-deep-text-2); display: grid; place-items: center; cursor: pointer;
  transition: .15s; flex: none;
}
.p-mini:hover { color: var(--zx-gold-3); background: rgba(255, 255, 255, .08); }
.p-mini.on { color: var(--zx-cinnabar); }
.p-mini.on :deep(svg) { fill: currentColor; }

/* 中：控制 */
.p-controls { display: flex; align-items: center; gap: 8px; flex: none; }
.p-btn {
  width: 30px; height: 30px; border: 0; border-radius: 50%; background: none;
  color: var(--zx-deep-text-2); display: grid; place-items: center;
  cursor: pointer; transition: .15s;
}
.p-btn:hover { color: var(--zx-gold-3); }
.p-btn.on { color: var(--zx-gold-2); }
.p-play {
  width: 40px; height: 40px; border-radius: 50%; border: 0; cursor: pointer;
  display: grid; place-items: center; color: #1B2A2C; margin: 0 3px;
  background: linear-gradient(140deg, #F3E3BC, #C9A15B);
  box-shadow: 0 0 0 3px rgba(201, 161, 91, .16), 0 4px 14px rgba(201, 161, 91, .4);
  transition: .18s;
}
.p-play:hover { transform: scale(1.06); box-shadow: 0 0 0 4px rgba(201, 161, 91, .22), 0 6px 18px rgba(201, 161, 91, .5); }

/* 波形 */
.p-wave { flex: 1; min-width: 120px; display: flex; align-items: center; gap: 10px; }
.p-time {
  font-size: 10.5px; color: var(--zx-deep-text-3); font-variant-numeric: tabular-nums;
  flex: none; letter-spacing: .3px;
}
.wave {
  flex: 1; height: 30px; display: flex; align-items: center; gap: 1.5px;
  cursor: pointer; overflow: hidden;
}
.wave i {
  flex: 1; min-width: 1.2px; border-radius: 1px; transition: background .12s;
}

/* 右 */
.p-right { display: flex; align-items: center; gap: 7px; flex: none; }
.vol {
  width: 66px; height: 4px; border-radius: 2px; cursor: pointer;
  background: rgba(255, 255, 255, .16); position: relative; flex: none;
}
.vol i {
  position: absolute; left: 0; top: 0; bottom: 0; border-radius: 2px;
  background: linear-gradient(90deg, #C9A15B, #E8D8AC);
}

@media (max-width: 1240px) {
  .p-left { width: 210px; }
  .vol { display: none; }
}
@media (max-width: 980px) {
  .p-left .p-mini { display: none; }
  .p-right .p-mini:last-child { display: none; }
}
</style>
