<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useStore } from '../stores'
import { api } from '../api'
import ZxIcon from '../components/common/ZxIcon.vue'

const route = useRoute()
const router = useRouter()
const store = useStore()

const q = ref(String(route.query.q || '高山流水'))
const keyword = ref(q.value)

const groups = [
  { label: '全部', count: 128 },
  { label: '歌曲', count: 56 },
  { label: '歌单', count: 12 },
  { label: '专辑', count: 8 },
  { label: '创作者', count: 6 },
  { label: '用户', count: 46 },
]
const group = ref(0)

const designResults = [
  {
    title: '高山流水', tag: '原唱', tag2: 'AI创作', sub: '知弦AI | 古风 · 意境激越',
    plays: '04:28', img: '/assets/art-sq-01.png',
  },
  {
    title: '高山流水 · 纯音乐', tag: '音乐', tag2: '', sub: '云声音乐 | 古琴 · 竹笛',
    plays: '05:12', img: '/assets/art-sq-06.png',
  },
  {
    title: '高山流水 (男声版)', tag: 'AI演唱', tag2: '', sub: '知弦AI | 国风 · 抒情',
    plays: '03:56', img: '/assets/art-sq-07.png',
  },
  {
    title: '高山流水 (女声版)', tag: 'AI演唱', tag2: '', sub: '知弦AI | 国风 · 清逸',
    plays: '04:01', img: '/assets/art-sq-02.png',
  },
]

const results = computed(() => {
  const kw = keyword.value.trim()
  const real = (store.projects || []).filter((p: any) =>
    !kw || String(p.title || '').includes(kw) || String(p.topic || '').includes(kw)
  )
  if (real.length) {
    return real.map((p: any) => ({
      id: p.id,
      title: p.title || '未命名作品',
      tag: p.status === 'ready' ? '原创' : 'AI创作',
      tag2: '',
      sub: `知弦AI | ${p.topic || '国风 · 抒情'}`,
      plays: '04:00',
      img: '/assets/art-album-main.png',
    }))
  }
  return designResults
})

function search() {
  router.replace({ path: '/search', query: { q: keyword.value } })
}
function playOne(t: any) {
  store.playTrack({
    id: t.id || 'search-' + t.title,
    title: t.title, subtitle: t.sub,
    cover: t.img,
    url: t.id ? api.audioUrl(t.id) : '',
  })
  router.push('/player')
}
</script>

<template>
  <div class="sr">
    <div class="sr-bar">
      <ZxIcon name="search" :size="15" />
      <input v-model="keyword" placeholder="搜索歌曲、歌手、风格或灵感..." @keyup.enter="search" />
      <button class="zx-btn zx-btn-sm" @click="search">搜索</button>
    </div>

    <div class="sr-body">
      <aside class="sr-side">
        <button
          v-for="(g, i) in groups" :key="g.label"
          class="sr-group" :class="{ active: group === i }"
          @click="group = i"
        >
          <span>{{ g.label }}</span>
          <b>({{ g.count }})</b>
        </button>
      </aside>

      <div class="sr-main">
        <div class="sr-head">
          <p>共找到 <b>56</b> 首歌曲 “{{ keyword }}”</p>
          <div class="sr-sort">综合排序 <ZxIcon name="down" :size="11" /></div>
        </div>

        <div class="sr-list">
          <div v-for="(r, i) in results" :key="r.title + i" class="sr-row" @click="playOne(r)">
            <button class="sr-play"><ZxIcon name="play" :size="10" /></button>
            <div class="sr-cover" :style="{ backgroundImage: `url(${r.img})` }" />
            <div class="sr-txt">
              <div class="sr-title">
                {{ r.title }}
                <span class="zx-tag gold">{{ r.tag }}</span>
                <span v-if="r.tag2" class="zx-tag">{{ r.tag2 }}</span>
              </div>
              <div class="sr-sub">{{ r.sub }}</div>
            </div>
            <div class="sr-wave">
              <i v-for="n in 14" :key="n" :style="{ height: (22 + ((n * 13) % 62)) + '%' }" />
            </div>
            <span class="sr-dur">{{ r.plays }}</span>
            <div class="sr-ops">
              <button title="喜欢" @click.stop><ZxIcon name="heart" :size="14" /></button>
              <button title="下载" @click.stop><ZxIcon name="download" :size="14" /></button>
              <button title="更多" @click.stop><ZxIcon name="more" :size="14" /></button>
            </div>
          </div>
        </div>

        <div v-if="!results.length" class="zx-empty">
          <div class="ico">⌕</div>
          没有找到与 “{{ keyword }}” 相关的歌曲
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sr { max-width: 1240px; }

.sr-bar {
  display: flex; align-items: center; gap: 9px;
  height: 40px; padding: 0 14px; border-radius: 999px;
  background: rgba(255, 255, 255, .94); color: var(--zx-ink-3);
  box-shadow: 0 6px 20px rgba(0, 0, 0, .18);
}
.sr-bar input {
  flex: 1; min-width: 0; border: 0; background: none; outline: none;
  font-size: 13px; color: var(--zx-ink);
}
.sr-bar input::placeholder { color: var(--zx-ink-4); }
.sr-bar .zx-btn { background: var(--zx-jade); border-color: transparent; color: #fff; }

.sr-body { display: flex; gap: 18px; margin-top: 16px; align-items: flex-start; }
.sr-side { width: 148px; flex: none; display: flex; flex-direction: column; gap: 2px; }
.sr-group {
  display: flex; align-items: center; justify-content: space-between;
  height: 32px; padding: 0 12px; border: 0; border-radius: 7px; cursor: pointer;
  background: transparent; color: var(--zx-deep-text-2); font-size: 12.5px; transition: .15s;
}
.sr-group b { font-weight: 400; font-size: 11px; color: var(--zx-deep-text-3); }
.sr-group:hover { background: rgba(255, 255, 255, .07); color: #EAF3F1; }
.sr-group.active {
  background: linear-gradient(100deg, rgba(238, 246, 242, .95), rgba(226, 238, 234, .85));
  color: #0C3C46; font-weight: 600;
}
.sr-group.active b { color: #2C5A62; }

.sr-main { flex: 1; min-width: 0; }
.sr-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.sr-head p { font-size: 12px; color: var(--zx-deep-text-3); }
.sr-head b { color: var(--zx-gold-3); font-weight: 600; }
.sr-sort {
  display: flex; align-items: center; gap: 3px; font-size: 11.5px;
  color: var(--zx-deep-text-3); cursor: pointer;
}

.sr-list { background: rgba(255, 255, 255, .05); border-radius: 10px; border: 1px solid rgba(255, 255, 255, .07); overflow: hidden; }
.sr-row {
  display: flex; align-items: center; gap: 11px; padding: 9px 14px; cursor: pointer;
  border-bottom: 1px solid rgba(255, 255, 255, .05); transition: .15s;
}
.sr-row:last-child { border-bottom: 0; }
.sr-row:hover { background: rgba(255, 255, 255, .06); }
.sr-play {
  width: 26px; height: 26px; border-radius: 50%; flex: none; cursor: pointer;
  border: 1px solid rgba(255, 255, 255, .22); background: transparent;
  color: var(--zx-deep-text-2); display: grid; place-items: center;
}
.sr-row:hover .sr-play { border-color: var(--zx-gold-2); color: var(--zx-gold-3); }
.sr-cover { width: 42px; height: 42px; border-radius: 6px; flex: none; background-size: cover; background-position: center; }
.sr-txt { flex: 1; min-width: 0; }
.sr-title {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; color: #EDF5F3;
}
.sr-title .zx-tag { font-size: 9.5px; padding: 1px 5px; }
.sr-sub { font-size: 10.5px; color: var(--zx-deep-text-3); margin-top: 3px; }
.sr-wave { display: flex; align-items: center; gap: 2px; height: 20px; width: 60px; flex: none; opacity: .55; }
.sr-wave i { flex: 1; border-radius: 1px; background: linear-gradient(180deg, #7FD3D6, #1B8F9A); }
.sr-dur { font-size: 11.5px; color: var(--zx-deep-text-3); font-variant-numeric: tabular-nums; flex: none; }
.sr-ops { display: flex; gap: 2px; flex: none; }
.sr-ops button {
  width: 24px; height: 24px; border: 0; border-radius: 50%; background: none;
  color: var(--zx-deep-text-3); display: grid; place-items: center; cursor: pointer;
}
.sr-ops button:hover { color: var(--zx-gold-3); background: rgba(255, 255, 255, .08); }

@media (max-width: 1000px) { .sr-side, .sr-wave { display: none; } }
</style>
