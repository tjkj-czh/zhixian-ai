<script setup lang="ts">
import { computed } from 'vue'
import ZIcon from '../components/ZIcon.vue'
import { albumOf, np, tracks } from '../stores/catalog'
import { song, playing, playerOpen, position, duration, volume, localAudio, toggle, prevTrack, nextTrack, seek, setVolume, restart, repeatToggle, dismissPlayer, curLen } from '../stores/player'
import { toast, dialog, zBtn } from '../stores/ui'
import { toggleLike, demoToast, vlyricClick, vtabClick, playSong } from '../lib/actions'

function newPlaylist() {
  dialog('新建歌单', '<input id="playlistName" placeholder="歌单名称">' + zBtn('保存', 'playlist-save', 'check', 'primary'))
}

/**
 * 音乐播放 / 沉浸播放（引擎 v2player 的 Vue 原位移植）。
 */
const props = defineProps<{ night?: boolean }>()

const LYRICS = ['山外青山云水长', '一曲弦歌寄思量', '风过竹林闻旧梦', '月照江心映故乡', '高山流水知音在', '不负人间一段情', '千里相逢终有期', '山水依旧伴君行']
const NIGHT_INFO: Array<[string, string]> = [
  ['歌曲时长', ''], ['节奏(BPM)', '76'], ['调性', 'G 大调'], ['风格', '中国风 · 抒情'], ['题材', '山水 · 知音 · 人生'],
]
const NIGHT_RELATED = ['高山流水', '听松', '云间鹤']
const RELATED_CARDS = ['故园春', '云间行', '月下盟', '江雨', '听松', '归雁', '雪山谣', '荷风']
const PLAYER_ACTIONS: Array<[string, string, string]> = [
  ['喜欢', 'like', 'heart'], ['收藏专辑', 'new-playlist', 'plus'], ['下载', 'export', 'download'], ['更多', 'go:player-night', 'more'],
]

const title = computed(() => np.value ? np.value.t : (song.value === 0 ? '山水知音' : tracks[song.value]))
const cover = computed(() => (np.value ? np.value.art : 'album' + albumOf(song.value)))
const curLenText = computed(() => curLen())
const durText = computed(() => {
  const l = duration.value
  return playerOpen && l !== null ? fmt(l) : curLen()
})
const seekMax = computed(() => duration.value ?? 272)
const localName = computed(() => localAudio.value?.name || '')

function fmt(s: number) {
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`
}
function posText() { return fmt(position.value) }
function shuffle() {
  np.value = null
  song.value = (song.value + 1 + Math.floor(Math.random() * 5)) % 6
}
function playerAction(act: string) {
  if (act === 'like') toggleLike(song.value)
  else if (act === 'new-playlist') newPlaylist()
  else if (act === 'export') demoToast('export')
  else if (act === 'go:player-night') go('player-night')
  else if (act === 'share') toast('示例作品暂不提供公开分享链接')
}

function go(p: string) { location.hash = p }

function waveRects(n: number, seed: number) {
  return Array.from({ length: n }, (_, i) => {
    const h = 2 + Math.abs(Math.sin(i * 0.43 + seed) * Math.cos(i * 0.14 + seed)) * (8 + 26 * Math.exp(-Math.pow((i - n * 0.27) / (n * 0.17), 2)))
    return {
      x: +(i * 400 / n).toFixed(6), y: +(24 - h / 2).toFixed(6),
      w: +Math.max(0.8, 400 / n - 1.4).toFixed(6), h: +h.toFixed(6),
      fill: i < n * 0.4 ? '#e8c783' : '#79c7cb',
    }
  })
}
</script>

<template>
  <!-- 沉浸播放（night 变体） -->
  <div v-if="night" class="z-night">
    <div class="z-night-art"></div>
    <div class="z-night-water"></div>
    <div class="z-night-grid">
      <div>
        <div class="z-vinyl-big" :class="{ spinning: playing }">
          <img class="" src="/assets/vinyl-label.webp" alt="">
          <div class="z-tonearm"></div>
        </div>
        <div class="z-full-controls">
          <small v-if="localAudio" class="zx-full-local">本地试听：{{ localName }} <button class="z-plain" @click="dismissPlayer()"><ZIcon n="close" /></button></small>
          <small v-else class="zx-full-local">示例歌曲 · 尚未接入真实音源</small>
          <div class="z-full-progress">
            <svg class="z-wave" viewBox="0 0 400 48" preserveAspectRatio="none" aria-hidden="true">
              <rect v-for="(r, i) in waveRects(125, 3)" :key="i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" :fill="r.fill" />
            </svg>
            <div>
              <span id="time">{{ posText() }}</span>
              <input id="seek" type="range" min="0" :max="seekMax" :value="position" aria-label="播放进度" @input="seek(Number(($event.target as HTMLInputElement).value))">
              <span>{{ durText }}</span>
            </div>
          </div>
          <div class="z-transport">
            <button class="z-plain" aria-label="随机" @click="shuffle()"><ZIcon n="sliders" /></button>
            <button class="z-plain" aria-label="上一首" @click="prevTrack()"><ZIcon n="prev" /></button>
            <button class="z-play" aria-label="播放/暂停" @click="toggle()"><ZIcon :n="playing ? 'pause' : 'play'" /></button>
            <button class="z-plain" aria-label="下一首" @click="nextTrack()"><ZIcon n="next" /></button>
            <button class="z-plain" aria-label="循环" @click="repeatToggle()"><ZIcon n="clock" /></button>
            <ZIcon n="volume" /><input type="range" id="volume" min="0" max="100" :value="volume" aria-label="音量" @input="setVolume(Number(($event.target as HTMLInputElement).value))">
            <button class="z-plain" aria-label="创作工具" @click="go('studio')"><ZIcon n="sliders" /></button>
          </div>
        </div>
      </div>
      <section class="z-night-lyrics">
        <h1>{{ title }} <em>原创</em></h1>
        <p>知弦 AI 创作 · 古风抒情</p>
        <div class="z-pill-actions">
          <button class="z-outline" @click="toggleLike(song)"><ZIcon n="heart" />喜欢</button>
          <button class="z-outline" @click="playerAction('share')"><ZIcon n="arrow" />分享</button>
          <button class="z-outline" @click="demoToast('export')"><ZIcon n="download" />下载</button>
        </div>
        <div class="z-lyric-lines">
          <button v-for="(l, i) in LYRICS" :key="i" :class="{ on: i === 4 }" @click="vlyricClick($event)">{{ l }}</button>
        </div>
        <div class="z-tabs">
          <button v-for="(t, i) in ['歌词', '曲谱', '创作信息']" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'lyrics')">{{ t }}</button>
        </div>
      </section>
      <aside class="z-night-info">
        <img class="" :src="`/assets/${cover}.webp`" alt="">
        <h3>所属专辑 · 山水清音</h3>
        <p v-for="x in NIGHT_INFO" :key="x[0]">{{ x[0] }} <span>{{ x[0] === '歌曲时长' ? curLenText : x[1] }}</span></p>
        <hr>
        <h3>相关歌曲</h3>
        <a v-for="(x, i) in NIGHT_RELATED" :key="x" class="z-side-list" href="#player" @click.prevent="playSong(i, { title: x, art: 'related' + i, len: undefined })">
          <img class="" :src="`/assets/related${i}.webp`" alt=""><span>{{ x }}<small>知弦AI</small></span>
        </a>
        <button class="z-outline" @click="go('player')"><ZIcon n="music" />经典播放器</button>
      </aside>
    </div>
  </div>

  <!-- 经典播放器 -->
  <div v-else class="z-fullplayer">
    <div class="z-player-top">
      <div class="z-album-large">
        <div class="z-disc" :class="{ spinning: playing }"></div>
        <img class="" :src="`/assets/${cover}.webp`" alt="">
      </div>
      <section class="z-player-info">
        <h1>{{ title }} <em>原创</em></h1>
        <p><ZIcon n="user" /> 知弦AI · 子期演唱 ›</p>
        <p><ZIcon n="grid" /> 专辑：山水知音</p>
        <p><ZIcon n="music" /> 风格：新国风 · 抒情</p>
        <p><ZIcon n="wave" /> 时长：{{ curLenText }}</p>
        <p><em>HD</em> 无损 48kHz（示意）</p>
        <div class="z-player-actions">
          <div v-for="[t, act, icon] in PLAYER_ACTIONS" :key="t">
            <button class="z-mini" @click="playerAction(act)"><ZIcon :n="icon" /></button><small>{{ t }}</small>
          </div>
        </div>
      </section>
      <aside class="z-lyrics-panel">
        <div class="z-tabs">
          <button v-for="(t, i) in ['歌词', '评论', '详情', '同专辑']" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'lyrics')">{{ t }}</button>
        </div>
        <div class="z-lyric-lines">
          <button v-for="(l, i) in LYRICS" :key="i" :class="{ on: i === 4 }" @click="vlyricClick($event)">{{ l }}</button>
        </div>
        <div class="z-lyric-ornament">♧</div>
      </aside>
      <!-- 引擎结构：控制条位于 .z-player-top 网格第二行（列 1/3），歌词面板跨两行 -->
      <div class="z-full-controls">
        <small v-if="localAudio" class="zx-full-local">本地试听：{{ localName }} <button class="z-plain" @click="dismissPlayer()"><ZIcon n="close" /></button></small>
        <small v-else class="zx-full-local">示例歌曲 · 尚未接入真实音源</small>
        <div class="z-full-progress">
          <svg class="z-wave" viewBox="0 0 400 48" preserveAspectRatio="none" aria-hidden="true">
            <rect v-for="(r, i) in waveRects(125, 3)" :key="i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" :fill="r.fill" />
          </svg>
          <div>
            <span id="time">{{ posText() }}</span>
            <input id="seek" type="range" min="0" :max="seekMax" :value="position" aria-label="播放进度" @input="seek(Number(($event.target as HTMLInputElement).value))">
            <span>{{ durText }}</span>
          </div>
        </div>
        <div class="z-transport">
          <button class="z-plain" aria-label="随机" @click="shuffle()"><ZIcon n="sliders" /></button>
          <button class="z-plain" aria-label="上一首" @click="prevTrack()"><ZIcon n="prev" /></button>
          <button class="z-play" aria-label="播放/暂停" @click="toggle()"><ZIcon :n="playing ? 'pause' : 'play'" /></button>
          <button class="z-plain" aria-label="下一首" @click="nextTrack()"><ZIcon n="next" /></button>
          <button class="z-plain" aria-label="循环" @click="repeatToggle()"><ZIcon n="clock" /></button>
          <ZIcon n="volume" /><input type="range" id="volume" min="0" max="100" :value="volume" aria-label="音量" @input="setVolume(Number(($event.target as HTMLInputElement).value))">
          <button class="z-plain" aria-label="创作工具" @click="go('studio')"><ZIcon n="sliders" /></button>
        </div>
      </div>
    </div>
    <section class="z-related">
      <div class="z-tabs">
        <button v-for="(t, i) in ['播放列表 (12)', '相关推荐', '同专辑']" :key="t" :class="{ on: i === 1 }" @click="vtabClick($event, 'related')">{{ t }}</button>
      </div>
      <div class="z-cards z-related-cards" :style="{ '--cols': 8 }">
        <article v-for="(x, i) in RELATED_CARDS" :key="i" class="z-card">
          <div class="z-art">
            <img class="" :src="`/assets/related${i}.webp`" alt="">
            <button class="z-cardplay " :data-tip="x" :aria-label="'查看 ' + x" @click="playSong(i % 6, { title: x, art: 'related' + i })">
              <ZIcon n="play" />
            </button>
          </div>
          <div class="z-cardtext"><b>{{ x }}</b><small>知弦AI</small></div>
        </article>
      </div>
    </section>
  </div>
</template>
