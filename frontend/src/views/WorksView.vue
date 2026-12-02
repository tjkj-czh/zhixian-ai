<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import { api } from '../api'
import ZxIcon from '../components/common/ZxIcon.vue'

const store = useStore()
const router = useRouter()

const stats = [
  { label: '全部', value: '1,248', icon: 'music' },
  { label: '收藏', value: '268', icon: 'heart' },
  { label: '歌单', value: '32', icon: 'list' },
  { label: '专辑', value: '18', icon: 'album' },
  { label: '原创作品', value: '126', icon: 'wave' },
]
const stat = ref(0)

const playlists = [
  { title: '故乡的月光', count: '126首', img: '/assets/art-wd-01.png' },
  { title: '山河与家园', count: '88首', img: '/assets/art-wd-03.png' },
  { title: '古风雅韵', count: '64首', img: '/assets/art-wd-05.png' },
  { title: '爱情絮语', count: '102首', img: '/assets/art-wd-06.png' },
  { title: '人生旅途', count: '56首', img: '/assets/art-wd-02.png' },
]

const albums = [
  { title: '山河赋', sub: '原创专辑 · 12首', img: '/assets/art-sq-01.png' },
  { title: '江南烟雨', sub: '古风专辑 · 10首', img: '/assets/art-sq-02.png' },
  { title: '思乡曲', sub: '原创专辑 · 8首', img: '/assets/art-sq-05.png' },
  { title: '爱在星河', sub: '情歌专辑 · 10首', img: '/assets/art-sq-06.png' },
  { title: '战歌 · 长歌行', sub: '史诗专辑 · 8首', img: '/assets/art-sq-07.png' },
  { title: '四季吟', sub: '自然风光 · 9首', img: '/assets/art-sq-03.png' },
]

const filters = {
  types: ['全部', '原创', 'AI创作', '翻唱', '伴奏', '纯音乐'],
  styles: [
    { name: '爱情', img: '/assets/art-sq-01.png' },
    { name: '思乡', img: '/assets/art-sq-04.png' },
    { name: '山水', img: '/assets/art-sq-02.png' },
    { name: '战争', img: '/assets/art-sq-06.png' },
    { name: '励志', img: '/assets/art-sq-07.png' },
    { name: '赞美', img: '/assets/art-sq-03.png' },
  ],
}

const designTracks = [
  { title: '村口的老树', singer: '知弦AI', album: '思乡曲', dur: '03:40', source: 'AI创作', liked: true },
  { title: '山河远歌', singer: '知弦AI', album: '山河赋', dur: '04:28', source: '原创', liked: false },
  { title: '云水间', singer: '知弦AI', album: '山河赋', dur: '04:12', source: 'AI创作', liked: false },
  { title: '故园春', singer: '知弦AI', album: '四季吟', dur: '03:56', source: '原创', liked: false },
]

const tracks = computed(() => {
  const real = store.projects || []
  if (real.length) {
    return real.map((p: any, i: number) => ({
      id: p.id,
      title: p.title || '未命名作品',
      singer: '知弦AI',
      album: p.topic || '自由创作',
      dur: '04:00',
      source: p.status === 'ready' ? '原创' : 'AI创作',
      liked: i === 0,
    }))
  }
  return designTracks.map((t) => ({ ...t, id: t.title }))
})

const selected = ref<string[]>([])
function toggleSel(id: string) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((x) => x !== id)
    : [...selected.value, id]
}

function playOne(t: any) {
  store.playTrack({
    id: t.id, title: t.title, subtitle: `知弦AI · ${t.album}`,
    cover: '/assets/art-album-main.png',
    url: t.id ? api.audioUrl(t.id) : '',
  })
  router.push('/player')
}

async function removeOne(t: any) {
  if (!confirm(`确定删除《${t.title}》？`)) return
  try {
    await api.deleteProject(t.id)
    await store.fetchProjects()
  } catch (e: any) { alert(e.message || '删除失败') }
}

onMounted(() => { store.fetchProjects().catch(() => {}) })
</script>

<template>
  <div class="lib-page">
    <div class="lib-main">
      <!-- 标题横幅 -->
      <header class="lib-head">
        <h1>音乐库 <span class="zx-seal">藏</span></h1>
        <p>收藏灵感，聆听心声，管理你的所有音乐作品</p>
      </header>

      <!-- 统计胶囊 -->
      <div class="stats">
        <button
          v-for="(s, i) in stats" :key="s.label"
          class="stat" :class="{ active: stat === i }"
          @click="stat = i"
        >
          <ZxIcon :name="s.icon" :size="13" />
          <span>{{ s.label }}</span>
          <b>({{ s.value }})</b>
        </button>
      </div>

      <!-- 我的歌单 -->
      <div class="zx-sec">
        <span class="zx-sec-title"><ZxIcon name="music" :size="15" class="ico" />我的歌单</span>
        <span class="zx-sec-count">共 32 个</span>
        <div class="grow" />
        <button class="zx-btn zx-btn-sm create-btn"><ZxIcon name="plus" :size="12" /> 创建歌单</button>
        <span class="more">查看全部 <ZxIcon name="right" :size="11" /></span>
      </div>
      <div class="pl-row">
        <button class="pl-new" @click="router.push('/create')">
          <ZxIcon name="plus" :size="20" />
          <span>创建歌单</span>
        </button>
        <div v-for="p in playlists" :key="p.title" class="pl-card">
          <div class="pl-img" :style="{ backgroundImage: `url(${p.img})` }">
            <span class="pl-count">{{ p.count }}</span>
          </div>
          <b>{{ p.title }}</b>
          <span>{{ p.count }}</span>
        </div>
      </div>

      <!-- 专辑推荐 -->
      <div class="zx-sec">
        <span class="zx-sec-title"><ZxIcon name="album" :size="15" class="ico" />专辑推荐</span>
        <span class="zx-sec-count">共 18 张</span>
        <div class="grow" />
        <span class="more">查看更多 <ZxIcon name="right" :size="11" /></span>
      </div>
      <div class="al-row">
        <div v-for="a in albums" :key="a.title" class="al-card">
          <div class="al-img" :style="{ backgroundImage: `url(${a.img})` }">
            <button class="al-play"><ZxIcon name="play" :size="10" /></button>
          </div>
          <b>{{ a.title }}</b>
          <span>{{ a.sub }}</span>
        </div>
      </div>

      <!-- 歌曲列表 -->
      <div class="zx-sec">
        <span class="zx-sec-title"><ZxIcon name="list" :size="15" class="ico" />歌曲列表</span>
        <span class="zx-sec-count">共 1,248 首</span>
        <div class="grow" />
        <div class="view-toggle">
          <button class="on"><ZxIcon name="list" :size="13" /></button>
          <button><ZxIcon name="grid" :size="13" /></button>
        </div>
        <button class="zx-btn zx-btn-sm sort-btn">最近添加 <ZxIcon name="down" :size="11" /></button>
      </div>

      <table class="zx-table tk-table">
        <thead>
          <tr>
            <th style="width:30px" />
            <th style="width:34px">歌曲</th>
            <th>歌曲</th>
            <th style="width:96px">歌手</th>
            <th style="width:120px">专辑</th>
            <th style="width:64px">时长</th>
            <th style="width:92px">创建来源</th>
            <th style="width:92px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(t, i) in tracks" :key="t.id + i">
            <td>
              <span class="cbx" :class="{ on: selected.includes(t.id) }" @click="toggleSel(t.id)">
                <ZxIcon v-if="selected.includes(t.id)" name="check" :size="9" />
              </span>
            </td>
            <td class="idx">{{ i + 1 }}</td>
            <td>
              <div class="tk-cell">
                <button class="mini-play" @click="playOne(t)"><ZxIcon name="play" :size="9" /></button>
                <b>{{ t.title }}</b>
                <button class="like" :class="{ on: t.liked }"><ZxIcon name="heart" :size="12" /></button>
              </div>
            </td>
            <td class="dim">{{ t.singer }}</td>
            <td class="dim">{{ t.album }}</td>
            <td class="dim num">{{ t.dur }}</td>
            <td><span class="zx-tag" :class="t.source === '原创' ? 'gold' : ''">{{ t.source }}</span></td>
            <td>
              <div class="ops">
                <button title="播放" @click="playOne(t)"><ZxIcon name="play" :size="12" /></button>
                <button title="更多"><ZxIcon name="more" :size="12" /></button>
                <button title="删除" @click="removeOne(t)"><ZxIcon name="trash" :size="12" /></button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!tracks.length" class="zx-empty">
        <div class="ico">♪</div>
        音乐库还空着，去创作第一首歌吧
      </div>
    </div>

    <!-- 右侧分类筛选 -->
    <aside class="lib-rail">
      <div class="rail-title"><ZxIcon name="filter" :size="14" /> 分类筛选</div>

      <div class="rail-group">
        <div class="rail-sub"><ZxIcon name="music" :size="12" /> 音乐类型</div>
        <div class="chips">
          <button
            v-for="(t, i) in filters.types" :key="t"
            class="chip" :class="{ on: i === 0 }"
          >{{ t }}</button>
        </div>
      </div>

      <div class="rail-group">
        <div class="rail-sub"><ZxIcon name="sparkle" :size="12" /> 题材风格</div>
        <div class="style-grid">
          <button v-for="s in filters.styles" :key="s.name" class="style-chip">
            <span class="style-thumb" :style="{ backgroundImage: `url(${s.img})` }" />
            <span>{{ s.name }}</span>
          </button>
        </div>
      </div>

      <button class="rail-more">更多分类 <ZxIcon name="down" :size="11" /></button>
    </aside>
  </div>
</template>

<style scoped>
.lib-page { display: flex; gap: 16px; align-items: flex-start; }
.lib-main { flex: 1; min-width: 0; }

/* 标题横幅 */
.lib-head {
  position: relative; padding: 20px 24px 18px; border-radius: 12px; margin-bottom: 14px;
  background:
    linear-gradient(95deg, rgba(252, 254, 252, .97) 0%, rgba(248, 252, 250, .88) 38%, rgba(240, 248, 245, .36) 66%, rgba(238, 247, 244, .1) 100%),
    url('/assets/banner-landscape.png') right center / cover no-repeat;
  border: 1px solid var(--zx-line);
  box-shadow: var(--zx-shadow-sm);
}
.lib-head h1 {
  font-family: var(--zx-serif); font-size: 27px; color: var(--zx-ink);
  letter-spacing: 2px; display: flex; align-items: center; gap: 8px;
}
.lib-head p { font-size: 12.5px; color: var(--zx-ink-3); margin-top: 7px; }

/* 统计胶囊 */
.stats { display: flex; gap: 9px; flex-wrap: wrap; margin-bottom: 4px; }
.stat {
  display: inline-flex; align-items: center; gap: 6px;
  height: 34px; padding: 0 16px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--zx-line); background: #fff; color: var(--zx-ink-2);
  font-size: 12.5px; transition: .16s;
}
.stat b { font-weight: 600; font-size: 12px; }
.stat:hover { border-color: var(--zx-jade); color: var(--zx-jade); }
.stat.active {
  background: linear-gradient(135deg, #17808C, #0E6470); border-color: transparent;
  color: #fff; box-shadow: 0 4px 14px rgba(21, 124, 136, .28);
}

.create-btn { border-radius: 999px; }
.view-toggle {
  display: flex; border: 1px solid var(--zx-line); border-radius: 6px; overflow: hidden;
  background: #fff; margin-right: 8px;
}
.view-toggle button {
  width: 28px; height: 26px; border: 0; background: none; cursor: pointer;
  display: grid; place-items: center; color: var(--zx-ink-3);
}
.view-toggle button.on { background: var(--zx-jade-pale); color: var(--zx-jade); }
.sort-btn { border-radius: 6px; }

/* 歌单 */
.pl-row { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
.pl-new {
  height: 100px; border-radius: 9px; cursor: pointer;
  border: 1px dashed var(--zx-line); background: rgba(255, 255, 255, .6);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
  color: var(--zx-ink-3); font-size: 11.5px; transition: .16s;
}
.pl-new:hover { border-color: var(--zx-jade); color: var(--zx-jade); background: #fff; }
.pl-card { cursor: pointer; min-width: 0; }
.pl-img {
  height: 100px; border-radius: 9px; background-size: cover; background-position: center;
  position: relative; box-shadow: var(--zx-shadow-sm); transition: .18s; margin-bottom: 6px;
}
.pl-card:hover .pl-img { transform: translateY(-2px); box-shadow: var(--zx-shadow); }
.pl-count {
  position: absolute; right: 6px; bottom: 6px;
  padding: 1px 7px; border-radius: 999px; font-size: 9.5px;
  background: rgba(9, 40, 48, .66); color: #EAF3F1; backdrop-filter: blur(3px);
}
.pl-card b { display: block; font-size: 12px; color: var(--zx-ink); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pl-card span { display: block; font-size: 10.5px; color: var(--zx-ink-3); margin-top: 1px; }

/* 专辑 */
.al-row { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
.al-card { cursor: pointer; min-width: 0; }
.al-img {
  height: 100px; border-radius: 9px; background-size: cover; background-position: center;
  position: relative; box-shadow: var(--zx-shadow-sm); transition: .18s; margin-bottom: 6px;
}
.al-card:hover .al-img { transform: translateY(-2px); box-shadow: var(--zx-shadow); }
.al-play {
  position: absolute; right: 6px; bottom: 6px; width: 22px; height: 22px;
  border-radius: 50%; border: 0; cursor: pointer; display: grid; place-items: center;
  background: rgba(255, 255, 255, .9); color: var(--zx-deep-2);
}
.al-card b { display: block; font-size: 12px; color: var(--zx-ink); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.al-card span { display: block; font-size: 10.5px; color: var(--zx-ink-3); margin-top: 1px; }

/* 歌曲表 */
.tk-table { background: #fff; border-radius: 10px; overflow: hidden; border: 1px solid var(--zx-line); }
.tk-table thead th { background: var(--zx-paper-2); padding: 8px 10px; }
.tk-table tbody td { vertical-align: middle; padding: 6px 10px; }
.cbx {
  width: 14px; height: 14px; border-radius: 3px; border: 1px solid var(--zx-line);
  display: grid; place-items: center; cursor: pointer; background: #fff; color: #fff;
}
.cbx.on { background: var(--zx-jade); border-color: var(--zx-jade); }
.tk-cell { display: flex; align-items: center; gap: 8px; }
.mini-play {
  width: 22px; height: 22px; border-radius: 50%; flex: none; cursor: pointer;
  border: 1px solid var(--zx-line); background: #fff; color: var(--zx-jade);
  display: grid; place-items: center;
}
.mini-play:hover { background: var(--zx-jade); color: #fff; border-color: var(--zx-jade); }
.tk-cell b { font-size: 12.5px; color: var(--zx-ink); font-weight: 500; }
.like { border: 0; background: none; cursor: pointer; color: var(--zx-ink-4); padding: 0; }
.like.on { color: var(--zx-cinnabar); }
.like.on :deep(svg) { fill: currentColor; }
.idx { color: var(--zx-ink-3); font-size: 11.5px; }
.dim { color: var(--zx-ink-2); font-size: 12px; }
.num { font-variant-numeric: tabular-nums; }
.ops { display: flex; gap: 3px; }
.ops button {
  width: 24px; height: 24px; border: 0; border-radius: 50%; background: none;
  color: var(--zx-ink-3); display: grid; place-items: center; cursor: pointer;
}
.ops button:hover { background: var(--zx-paper-2); color: var(--zx-jade); }
.ops button:last-child:hover { color: var(--zx-cinnabar); }

/* 右侧筛选 */
.lib-rail {
  width: var(--zx-rail-w); flex: none; padding: 16px 15px; border-radius: 12px;
  background: #fff; border: 1px solid var(--zx-line); box-shadow: var(--zx-shadow-sm);
}
.rail-title {
  display: flex; align-items: center; gap: 7px; font-size: 13.5px;
  font-weight: 600; color: var(--zx-ink); padding-bottom: 10px;
  border-bottom: 1px solid var(--zx-line-2);
}
.rail-group { margin-top: 14px; }
.rail-sub {
  display: flex; align-items: center; gap: 6px; font-size: 12px;
  color: var(--zx-ink-2); font-weight: 500; margin-bottom: 8px;
}
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  padding: 4px 12px; border-radius: 999px; cursor: pointer; font-size: 11.5px;
  border: 1px solid var(--zx-line); background: #fff; color: var(--zx-ink-2); transition: .15s;
}
.chip:hover { border-color: var(--zx-jade); color: var(--zx-jade); }
.chip.on { background: var(--zx-jade); border-color: var(--zx-jade); color: #fff; }
.style-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }
.style-chip {
  display: flex; align-items: center; gap: 5px; padding: 4px 6px 4px 4px;
  border-radius: 6px; border: 1px solid var(--zx-line); background: #fff;
  cursor: pointer; font-size: 11px; color: var(--zx-ink-2); transition: .15s;
}
.style-chip:hover { border-color: var(--zx-jade); color: var(--zx-jade); }
.style-thumb { width: 22px; height: 18px; border-radius: 3px; background-size: cover; background-position: center; flex: none; }
.rail-more {
  width: 100%; margin-top: 14px; padding: 7px 0; border-radius: 6px; cursor: pointer;
  border: 1px solid var(--zx-line); background: var(--zx-paper-2);
  font-size: 11.5px; color: var(--zx-ink-2);
  display: flex; align-items: center; justify-content: center; gap: 4px;
}
.rail-more:hover { border-color: var(--zx-jade); color: var(--zx-jade); }

@media (max-width: 1360px) {
  .pl-row, .al-row { grid-template-columns: repeat(4, 1fr); }
}
</style>
