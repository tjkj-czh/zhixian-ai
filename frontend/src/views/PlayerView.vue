<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import ZxIcon from '../components/common/ZxIcon.vue'

const store = useStore()
const router = useRouter()

const track = computed(() => store.player || {
  id: 'demo-shanhe-zhiyin',
  title: '山水知音',
  subtitle: '知弦AI · 子期演唱',
  cover: '/assets/cover-shanhe-zhiyin.png',
  url: '',
})

const meta = [
  { icon: 'disc', label: '专辑：山水知音' },
  { icon: 'wave', label: '风格：新国风 · 抒情' },
  { icon: 'clock', label: '时长：03:42' },
]

const lyrics = [
  '山外青山云水长',
  '一曲弦歌寄思量',
  '风过竹林闻旧梦',
  '月照江心映故乡',
  '高山流水知音在',
  '不负人间一段情',
  '千里相逢终有期',
  '山水依旧伴君行',
]
const activeLine = ref(4)

const lyTabs = ['歌词', '评论 436', '详情', '同专辑']
const lyTab = ref(0)

const listTabs = ['播放列表 (12)', '相关推荐', '同专辑歌曲']
const listTab = ref(1)

const related = [
  { title: '故园春', img: '/assets/art-sq-01.png' },
  { title: '云间行', img: '/assets/art-sq-02.png' },
  { title: '月下盟', img: '/assets/art-sq-03.png' },
  { title: '江南', img: '/assets/art-sq-04.png' },
  { title: '听松', img: '/assets/art-sq-05.png' },
  { title: '归雁', img: '/assets/art-sq-06.png' },
  { title: '雪山谣', img: '/assets/art-sq-07.png' },
  { title: '荷风', img: '/assets/art-sq-03.png' },
]

const liked = ref(true)
const current = ref(84)
const duration = ref(222)
const volume = ref(68)
const shuffleOn = ref(false)
const repeatOn = ref(false)

const ratio = computed(() => Math.min(1, current.value / duration.value))
const bars = computed(() => {
  const out: number[] = []
  for (let i = 0; i < 96; i++) {
    const base = Math.sin(i * 0.33) * 0.32 + Math.sin(i * 0.11 + 0.7) * 0.28
    const noise = ((i * 41) % 19) / 19 - 0.5
    const env = 0.5 + 0.5 * Math.sin((i / 96) * Math.PI)
    out.push(Math.max(12, Math.min(100, (base + noise * 0.45 + 0.58) * 100 * env + 12)))
  }
  return out
})

function fmt(s: number) {
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`
}
function seek(e: MouseEvent) {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  current.value = Math.round(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) * duration.value)
}
function play(item: { title: string; img: string }) {
  store.playTrack({ id: 'rel-' + item.title, title: item.title, subtitle: '知弦AI · 国风', cover: item.img, url: '' })
  current.value = 0
  store.playing = true
}

let timer: number | null = null
timer = window.setInterval(() => {
  if (store.playing && !track.value.url) {
    current.value = current.value >= duration.value ? 0 : current.value + 1
  }
}, 1000)
onBeforeUnmount(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <div class="playing">
    <div class="pg-top">
      <!-- 黑胶 -->
      <div class="vinyl">
        <div class="vinyl-disc" :class="{ spinning: store.playing }">
          <span class="disc-hole" />
        </div>
        <div class="vinyl-cover" :style="{ backgroundImage: `url(${track.cover})` }">
          <span class="cover-tag">原创专辑</span>
        </div>
      </div>

      <!-- 信息 -->
      <div class="pg-info">
        <div class="pg-title">
          <h1>{{ track.title }}</h1>
          <span class="zx-tag gold">原创</span>
        </div>
        <p class="pg-artist">{{ track.subtitle || '知弦AI · 子期演唱' }} <ZxIcon name="right" :size="12" /></p>

        <ul class="pg-meta">
          <li v-for="m in meta" :key="m.label">
            <ZxIcon :name="m.icon" :size="13" /> {{ m.label }}
          </li>
        </ul>

        <span class="hd">HD · 无损 48kHz</span>

        <div class="pg-actions">
          <button class="act" :class="{ on: liked }" @click="liked = !liked">
            <span class="act-ico"><ZxIcon name="heart" :size="16" /></span>
            <i>{{ liked ? '已喜欢' : '喜欢' }}</i>
          </button>
          <button class="act">
            <span class="act-ico"><ZxIcon name="plus" :size="16" /></span>
            <i>收藏专辑</i>
          </button>
          <button class="act">
            <span class="act-ico"><ZxIcon name="download" :size="16" /></span>
            <i>下载</i>
          </button>
          <button class="act">
            <span class="act-ico"><ZxIcon name="more" :size="16" /></span>
            <i>更多</i>
          </button>
        </div>

        <!-- 波形 -->
        <div class="pg-wave">
          <div class="wave" @click="seek">
            <i
              v-for="(h, i) in bars" :key="i"
              :style="{ height: h + '%', background: i / bars.length <= ratio ? 'linear-gradient(180deg,#F0E2BE,#C9A15B)' : 'rgba(233,242,240,.22)' }"
            />
          </div>
          <div class="wave-time">
            <span>{{ fmt(current) }}</span>
            <span>{{ fmt(duration) }}</span>
          </div>
        </div>

        <!-- 控制 -->
        <div class="pg-controls">
          <button class="c-btn" :class="{ on: shuffleOn }" @click="shuffleOn = !shuffleOn"><ZxIcon name="shuffle" :size="17" /></button>
          <button class="c-btn"><ZxIcon name="prev" :size="17" /></button>
          <button class="c-play" @click="store.playing = !store.playing">
            <ZxIcon :name="store.playing ? 'pause' : 'play'" :size="20" />
          </button>
          <button class="c-btn"><ZxIcon name="next" :size="17" /></button>
          <button class="c-btn" :class="{ on: repeatOn }" @click="repeatOn = !repeatOn"><ZxIcon name="repeat" :size="17" /></button>
          <div class="c-vol">
            <ZxIcon name="volume" :size="16" />
            <div class="vol-bar"><i :style="{ width: volume + '%' }" /></div>
          </div>
          <button class="c-btn"><ZxIcon name="list" :size="17" /></button>
        </div>
      </div>

      <!-- 歌词卡 -->
      <aside class="ly-card">
        <div class="ly-tabs">
          <button
            v-for="(t, i) in lyTabs" :key="t"
            class="ly-tab" :class="{ active: lyTab === i }"
            @click="lyTab = i"
          >{{ t }}</button>
        </div>
        <div class="ly-body">
          <p
            v-for="(l, i) in lyrics" :key="i"
            class="ly-line" :class="{ active: activeLine === i }"
            @click="activeLine = i"
          >{{ l }}</p>
        </div>
        <span class="ly-deco tl" /><span class="ly-deco br" />
      </aside>
    </div>

    <!-- 播放列表 -->
    <section class="pg-list">
      <div class="list-head">
        <div class="list-tabs">
          <button
            v-for="(t, i) in listTabs" :key="t"
            class="list-tab" :class="{ active: listTab === i }"
            @click="listTab = i"
          >{{ t }}</button>
        </div>
      </div>
      <div class="list-row">
        <button class="row-arrow left"><ZxIcon name="left" :size="14" /></button>
        <div class="cards">
          <div v-for="r in related" :key="r.title" class="rel-card" @click="play(r)">
            <div class="rel-img" :style="{ backgroundImage: `url(${r.img})` }">
              <button class="rel-play"><ZxIcon name="play" :size="10" /></button>
            </div>
            <b>{{ r.title }}</b>
            <span>知弦AI</span>
          </div>
        </div>
        <button class="row-arrow right"><ZxIcon name="right" :size="14" /></button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.playing {
  max-width: 1420px; display: flex; flex-direction: column;
  min-height: calc(100vh - var(--zx-topbar-h) - var(--zx-player-h) - 46px);
}
.pg-top { display: flex; gap: 22px; align-items: flex-start; }

/* ===== 黑胶 ===== */
.vinyl { position: relative; width: 342px; height: 262px; flex: none; }
.vinyl-disc {
  position: absolute; right: 0; top: 6px; width: 250px; height: 250px; border-radius: 50%;
  background:
    repeating-radial-gradient(circle at center, #101518 0 1px, #1E2529 1px 2.6px, #12171A 2.6px 4px);
  box-shadow: 0 16px 40px rgba(0, 0, 0, .5), inset 0 0 40px rgba(0, 0, 0, .7);
}
.vinyl-disc.spinning { animation: spin 14s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.disc-hole {
  position: absolute; left: 50%; top: 50%; width: 26px; height: 26px;
  transform: translate(-50%, -50%); border-radius: 50%;
  background: radial-gradient(circle, #C9A15B 0 26%, #6E5729 26% 48%, #20262A 48%);
}
.vinyl-cover {
  position: absolute; left: 0; top: 0; width: 246px; height: 258px;
  border-radius: 8px; background-size: cover; background-position: center;
  box-shadow: 0 14px 36px rgba(0, 0, 0, .55), 0 0 0 1px rgba(201, 161, 91, .3);
  z-index: 2;
}
.cover-tag {
  position: absolute; right: 9px; top: 12px;
  writing-mode: vertical-rl; font-family: var(--zx-serif);
  font-size: 10px; letter-spacing: 2px; color: #F0E3C6;
  text-shadow: 0 1px 6px rgba(0, 0, 0, .7);
}
.tonearm {
  position: absolute; right: 8px; top: -4px; width: 12px; height: 108px; z-index: 3;
  transform-origin: top center; transform: rotate(18deg);
  border-radius: 6px;
  background: linear-gradient(90deg, #6E5A32, #E4CE9C 40%, #8A7038);
  box-shadow: 0 3px 10px rgba(0, 0, 0, .45);
}
.tonearm i {
  position: absolute; bottom: -6px; left: 50%; transform: translateX(-50%);
  width: 20px; height: 12px; border-radius: 3px;
  background: linear-gradient(180deg, #DCC58F, #8B7136);
}

/* ===== 信息 ===== */
.pg-info { flex: 1; min-width: 0; padding-top: 6px; }
.pg-title { display: flex; align-items: center; gap: 9px; }
.pg-title h1 {
  font-family: var(--zx-serif); font-size: 27px; color: #F6EEDC;
  letter-spacing: 2px; font-weight: 700;
}
.pg-artist {
  display: flex; align-items: center; gap: 4px; margin-top: 7px;
  font-size: 12.5px; color: var(--zx-deep-text-2); cursor: pointer;
}
.pg-artist:hover { color: var(--zx-gold-3); }
.pg-meta { margin-top: 12px; display: flex; flex-direction: column; gap: 6px; }
.pg-meta li {
  display: flex; align-items: center; gap: 7px;
  font-size: 12px; color: var(--zx-deep-text-2);
}
.pg-meta li :deep(svg) { color: var(--zx-deep-text-3); }
.hd {
  display: inline-block; margin-top: 10px; padding: 2px 8px; border-radius: 3px;
  font-size: 9.5px; font-weight: 600; letter-spacing: .5px;
  color: #1F2A22; background: linear-gradient(135deg, #E4CE9C, #C9A15B);
}

.pg-actions { display: flex; gap: 16px; margin-top: 16px; }
.act { display: flex; flex-direction: column; align-items: center; gap: 5px; border: 0; background: none; cursor: pointer; }
.act-ico {
  width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center;
  border: 1px solid rgba(255, 255, 255, .2); background: rgba(255, 255, 255, .06);
  color: var(--zx-deep-text-2); transition: .16s;
}
.act:hover .act-ico { border-color: var(--zx-gold-line); color: var(--zx-gold-3); }
.act.on .act-ico { border-color: rgba(201, 161, 91, .7); color: #E6C27F; background: rgba(201, 161, 91, .14); }
.act i { font-style: normal; font-size: 10px; color: var(--zx-deep-text-3); }
.act.on i { color: #D9B978; }

/* 波形 */
.pg-wave { margin-top: 18px; }
.wave { display: flex; align-items: center; gap: 1.5px; height: 40px; cursor: pointer; }
.wave i { flex: 1; min-width: 1px; border-radius: 1px; }
.wave-time {
  display: flex; justify-content: space-between;
  font-size: 10px; color: var(--zx-deep-text-3); margin-top: 3px;
  font-variant-numeric: tabular-nums;
}

/* 控制 */
.pg-controls { display: flex; align-items: center; gap: 14px; margin-top: 8px; }
.c-btn {
  width: 30px; height: 30px; border: 0; border-radius: 50%; background: none; cursor: pointer;
  color: var(--zx-deep-text-2); display: grid; place-items: center; transition: .15s;
}
.c-btn:hover { color: var(--zx-gold-3); }
.c-btn.on { color: var(--zx-gold-2); }
.c-play {
  width: 46px; height: 46px; border-radius: 50%; border: 0; cursor: pointer;
  display: grid; place-items: center; color: #17333A;
  background: linear-gradient(140deg, #F5E7C6, #C9A15B);
  box-shadow: 0 0 0 3px rgba(201, 161, 91, .16), 0 6px 18px rgba(201, 161, 91, .42);
  transition: .18s;
}
.c-play:hover { transform: scale(1.05); }
.c-vol { display: flex; align-items: center; gap: 7px; color: var(--zx-deep-text-2); margin-left: auto; }
.vol-bar { width: 68px; height: 3px; border-radius: 2px; background: rgba(255, 255, 255, .18); position: relative; }
.vol-bar i { position: absolute; inset: 0 auto 0 0; border-radius: 2px; background: linear-gradient(90deg, #C9A15B, #EBD8A9); }

/* ===== 歌词卡 ===== */
.ly-card {
  width: 268px; flex: none; position: relative;
  padding: 14px 16px 18px; border-radius: 12px;
  background: linear-gradient(165deg, rgba(245, 250, 246, .96), rgba(232, 243, 239, .9));
  border: 1px solid rgba(201, 161, 91, .4);
  box-shadow: 0 12px 30px rgba(0, 0, 0, .22);
  color: var(--zx-ink);
  overflow: hidden;
}
.ly-tabs { display: flex; gap: 12px; border-bottom: 1px solid rgba(22, 50, 58, .1); padding-bottom: 8px; }
.ly-tab {
  border: 0; background: none; padding: 0 0 2px; cursor: pointer;
  font-size: 11.5px; color: var(--zx-ink-3); position: relative;
}
.ly-tab.active { color: var(--zx-ink); font-weight: 600; }
.ly-tab.active::after {
  content: ''; position: absolute; left: 0; right: 0; bottom: -9px; height: 2px;
  background: linear-gradient(90deg, var(--zx-gold), transparent);
}
.ly-body { margin-top: 12px; max-height: 292px; overflow-y: auto; padding-right: 2px; }
.ly-body::-webkit-scrollbar { width: 3px; }
.ly-body::-webkit-scrollbar-thumb { background: rgba(201, 161, 91, .4); border-radius: 2px; }
.ly-line {
  font-family: var(--zx-serif); font-size: 13px; line-height: 2.5;
  color: #4A666C; cursor: pointer; transition: .15s; padding: 0 6px;
  border-radius: 4px;
}
.ly-line:hover { color: var(--zx-ink); }
.ly-line.active {
  color: #8A6420; font-weight: 600;
  background: linear-gradient(90deg, rgba(201, 161, 91, .22), rgba(201, 161, 91, .04));
  box-shadow: inset 2px 0 0 var(--zx-gold);
}
.ly-deco { position: absolute; width: 34px; height: 34px; opacity: .5; pointer-events: none; }
.ly-deco.tl {
  left: 6px; top: 52px;
  border-left: 1px solid var(--zx-gold-line); border-top: 1px solid var(--zx-gold-line);
  border-radius: 6px 0 0 0;
}
.ly-deco.br {
  right: 6px; bottom: 6px;
  border-right: 1px solid var(--zx-gold-line); border-bottom: 1px solid var(--zx-gold-line);
  border-radius: 0 0 6px 0;
}

/* ===== 底部列表 ===== */
.pg-list { margin-top: auto; padding-top: 20px; }
.list-head { display: flex; align-items: center; margin-bottom: 10px; }
.list-tabs { display: flex; align-items: center; gap: 18px; }
.list-tab {
  border: 0; background: none; cursor: pointer; font-size: 12.5px;
  color: var(--zx-deep-text-3); position: relative; padding: 0 0 6px;
}
.list-tab.active { color: #F0E4C6; font-weight: 600; }
.list-tab.active::after {
  content: ''; position: absolute; left: 0; right: 0; bottom: 0; height: 2px;
  background: linear-gradient(90deg, var(--zx-gold-2), transparent);
}
.list-row { display: flex; align-items: center; gap: 8px; }
.row-arrow {
  width: 24px; height: 24px; flex: none; border-radius: 50%; cursor: pointer;
  border: 1px solid rgba(255, 255, 255, .14); background: rgba(255, 255, 255, .06);
  color: var(--zx-deep-text-2); display: grid; place-items: center;
}
.row-arrow:hover { border-color: var(--zx-gold-line); color: var(--zx-gold-3); }
.cards { flex: 1; display: grid; grid-template-columns: repeat(8, 1fr); gap: 11px; min-width: 0; }
.rel-card { cursor: pointer; min-width: 0; }
.rel-img {
  position: relative; aspect-ratio: 1 / 1; border-radius: 8px; margin-bottom: 6px;
  background-size: cover; background-position: center;
  box-shadow: 0 5px 14px rgba(0, 0, 0, .28); transition: .2s;
}
.rel-card:hover .rel-img { transform: translateY(-3px); box-shadow: 0 10px 22px rgba(0, 0, 0, .4); }
.rel-play {
  position: absolute; right: 6px; bottom: 6px; width: 20px; height: 20px;
  border-radius: 50%; border: 0; cursor: pointer; display: grid; place-items: center;
  background: rgba(255, 255, 255, .9); color: var(--zx-deep-2);
}
.rel-card b { display: block; font-size: 11.5px; color: #E9F2F0; font-weight: 500; }
.rel-card span { display: block; font-size: 9.5px; color: var(--zx-deep-text-3); margin-top: 1px; }

@media (max-width: 1280px) {
  .cards { grid-template-columns: repeat(6, 1fr); }
  .vinyl { width: 300px; }
  .vinyl-cover { width: 214px; height: 224px; }
  .vinyl-disc { width: 218px; height: 218px; }
}
</style>
