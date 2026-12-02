<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import { api } from '../api'
import ZxIcon from '../components/common/ZxIcon.vue'

const store = useStore()
const router = useRouter()
const view = ref<'grid' | 'list'>('grid')

const myPlaylists = [
  { title: '我喜欢的音乐', count: 128, desc: '收藏的心动旋律', img: '/assets/art-wd-01.png' },
  { title: '原创作品集', count: 36, desc: '我的 AI 原创歌曲', img: '/assets/art-wd-02.png' },
  { title: '思乡吟', count: 42, desc: '故乡 · 亲情 · 家园', img: '/assets/art-wd-03.png' },
  { title: '烽火长歌', count: 28, desc: '战争 · 家国 · 壮怀', img: '/assets/art-wd-04.png' },
  { title: '山水长吟', count: 50, desc: '自然 · 风景 · 潇洒', img: '/assets/art-wd-05.png' },
  { title: '情丝如弦', count: 31, desc: '爱情 · 甜蜜 · 守候', img: '/assets/art-wd-06.png' },
]

const recents = computed(() =>
  (store.projects || []).slice(0, 4).map((p: any) => ({
    id: p.id,
    title: p.title || '未命名作品',
    sub: `知弦AI · ${p.topic || '自由创作'}`,
    dur: '04:00',
  }))
)

function playOne(t: { id: string; title: string; sub: string }) {
  store.playTrack({
    id: t.id, title: t.title, subtitle: t.sub,
    cover: '/assets/art-album-main.png',
    url: api.audioUrl(t.id),
  })
  router.push('/player')
}

onMounted(() => { store.fetchProjects().catch(() => {}) })
</script>

<template>
  <div class="mm">
    <header class="mm-head">
      <div>
        <h1>我的歌单</h1>
        <p>共 6 个歌单 · 收藏每一段心动旋律</p>
      </div>
      <div class="mm-head-right">
        <button class="zx-btn zx-btn-primary zx-btn-sm"><ZxIcon name="plus" :size="12" /> 新建歌单</button>
        <div class="view-toggle">
          <button :class="{ on: view === 'grid' }" @click="view = 'grid'"><ZxIcon name="grid" :size="13" /></button>
          <button :class="{ on: view === 'list' }" @click="view = 'list'"><ZxIcon name="list" :size="13" /></button>
        </div>
      </div>
    </header>

    <div class="pl-grid" :class="{ list: view === 'list' }">
      <div v-for="p in myPlaylists" :key="p.title" class="pl-big" @click="router.push('/works')">
        <div class="pl-bg" :style="{ backgroundImage: `url(${p.img})` }" />
        <div class="pl-shade" />
        <span class="pl-badge">{{ p.count }}首</span>
        <button class="pl-more"><ZxIcon name="more" :size="14" /></button>
        <div class="pl-txt">
          <b>{{ p.title }}</b>
          <span>{{ p.desc }}</span>
        </div>
      </div>
    </div>

    <div class="zx-sec">
      <span class="zx-sec-title"><ZxIcon name="clock" :size="15" class="ico" />最近播放</span>
      <div class="grow" />
      <span class="more" @click="router.push('/works')">全部 <ZxIcon name="right" :size="11" /></span>
    </div>

    <div v-if="recents.length" class="recent-list">
      <div v-for="(r, i) in recents" :key="r.id" class="recent-row" @click="playOne(r)">
        <span class="r-idx">{{ String(i + 1).padStart(2, '0') }}</span>
        <div class="r-cover" style="background-image: url('/assets/art-album-main.png')" />
        <div class="r-txt">
          <b>{{ r.title }}</b>
          <span>{{ r.sub }}</span>
        </div>
        <span class="r-dur">{{ r.dur }}</span>
        <button class="r-play"><ZxIcon name="play" :size="11" /></button>
      </div>
    </div>
    <div v-else class="zx-empty">
      <div class="ico">♪</div>
      还没有播放记录，去播放一首歌吧
    </div>
  </div>
</template>

<style scoped>
.mm { max-width: 1180px; }
.mm-head {
  display: flex; align-items: flex-end; justify-content: space-between;
  padding: 4px 0 16px;
}
.mm-head h1 {
  font-family: var(--zx-serif); font-size: 26px; color: var(--zx-ink);
  letter-spacing: 2px; font-weight: 700;
}
.mm-head p { font-size: 12.5px; color: var(--zx-ink-3); margin-top: 6px; }
.mm-head-right { display: flex; align-items: center; gap: 9px; }
.view-toggle {
  display: flex; border: 1px solid var(--zx-line); border-radius: 6px;
  overflow: hidden; background: #fff;
}
.view-toggle button {
  width: 30px; height: 28px; border: 0; background: none; cursor: pointer;
  display: grid; place-items: center; color: var(--zx-ink-3);
}
.view-toggle button.on { background: var(--zx-jade-pale); color: var(--zx-jade); }

/* 歌单大卡 */
.pl-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.pl-grid.list { grid-template-columns: 1fr; }
.pl-big {
  position: relative; height: 132px; border-radius: 12px; overflow: hidden;
  cursor: pointer; box-shadow: var(--zx-shadow-sm); transition: .2s;
}
.pl-big:hover { transform: translateY(-3px); box-shadow: var(--zx-shadow-lg); }
.pl-bg { position: absolute; inset: 0; background-size: cover; background-position: center; transition: .3s; }
.pl-big:hover .pl-bg { transform: scale(1.05); }
.pl-shade {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(8, 40, 48, .05) 30%, rgba(8, 40, 48, .78) 100%);
}
.pl-badge {
  position: absolute; right: 10px; top: 10px; padding: 2px 9px;
  border-radius: 999px; font-size: 10px; color: #EAF3F1;
  background: rgba(8, 40, 48, .6); backdrop-filter: blur(4px);
}
.pl-more {
  position: absolute; right: 8px; bottom: 8px; width: 24px; height: 24px;
  border-radius: 50%; border: 0; cursor: pointer; color: #EAF3F1;
  background: rgba(255, 255, 255, .14); display: grid; place-items: center;
}
.pl-more:hover { background: rgba(201, 161, 91, .7); }
.pl-txt { position: absolute; left: 14px; bottom: 12px; right: 40px; }
.pl-txt b {
  display: block; font-family: var(--zx-serif); font-size: 16px; color: #F6FBF9;
  letter-spacing: .5px; text-shadow: 0 2px 8px rgba(0, 0, 0, .5);
}
.pl-txt span { display: block; font-size: 11px; color: rgba(240, 248, 245, .74); margin-top: 3px; }

/* 最近播放 */
.recent-list {
  background: #fff; border: 1px solid var(--zx-line); border-radius: 10px;
  overflow: hidden; box-shadow: var(--zx-shadow-sm);
}
.recent-row {
  display: flex; align-items: center; gap: 10px; padding: 9px 14px;
  cursor: pointer; border-bottom: 1px solid var(--zx-line-2);
}
.recent-row:last-child { border-bottom: 0; }
.recent-row:hover { background: var(--zx-paper-2); }
.r-idx { width: 20px; font-size: 11.5px; color: var(--zx-ink-3); }
.r-cover { width: 36px; height: 36px; border-radius: 5px; background-size: cover; background-position: center; }
.r-txt { flex: 1; min-width: 0; }
.r-txt b { display: block; font-size: 13px; color: var(--zx-ink); font-weight: 500; }
.r-txt span { display: block; font-size: 11px; color: var(--zx-ink-3); margin-top: 1px; }
.r-dur { font-size: 11.5px; color: var(--zx-ink-3); font-variant-numeric: tabular-nums; }
.r-play {
  width: 26px; height: 26px; border-radius: 50%; cursor: pointer;
  border: 1px solid var(--zx-line); background: #fff; color: var(--zx-jade);
  display: grid; place-items: center;
}
.r-play:hover { background: var(--zx-jade); color: #fff; border-color: var(--zx-jade); }

@media (max-width: 1100px) { .pl-grid { grid-template-columns: repeat(2, 1fr); } }
</style>
