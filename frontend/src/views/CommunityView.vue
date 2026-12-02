<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import ZxIcon from '../components/common/ZxIcon.vue'

const router = useRouter()
const store = useStore()

const genres = [
  { label: '热门推荐', icon: 'sparkle' },
  { label: '中国风', icon: 'music' },
  { label: '山水风景', icon: 'compass' },
  { label: '爱情', icon: 'heart' },
  { label: '战争史诗', icon: 'crown' },
  { label: '思乡怀旧', icon: 'home' },
  { label: '励志', icon: 'chart' },
  { label: '更多', icon: 'more' },
]
const genre = ref(0)

const albums = [
  { title: '月满江楼', sub: '中国风 · 10首', img: '/assets/art-sq-01.png' },
  { title: '花间琴语', sub: '古风轻音乐 · 8首', img: '/assets/art-sq-02.png' },
  { title: '云岭行', sub: '山水意境 · 12首', img: '/assets/art-sq-05.png' },
  { title: '壮歌天下', sub: '战争史诗 · 10首', img: '/assets/art-sq-06.png' },
  { title: '星河低语', sub: '治愈系 · 9首', img: '/assets/art-sq-05.png' },
]

const playlists = [
  { title: '知弦精选', count: '50首', img: '/assets/art-wd-01.png' },
  { title: '学习专注', count: '30首', img: '/assets/art-wd-02.png' },
  { title: '孤远随行', count: '42首', img: '/assets/art-wd-04.png' },
  { title: '古风国韵', count: '60首', img: '/assets/art-wd-05.png' },
  { title: '疗愈放松', count: '30首', img: '/assets/art-wd-06.png' },
]

const hot = [
  { title: '云水间', singer: '知弦AI', plays: '235.8万', img: '/assets/art-sq-03.png' },
  { title: '故乡的桥', singer: '云外清歌', plays: '189.4万', img: '/assets/art-sq-04.png' },
  { title: '血色黎明', singer: '知弦AI', plays: '162.7万', img: '/assets/art-sq-07.png' },
  { title: '花海无声', singer: '知弦AI', plays: '143.6万', img: '/assets/art-sq-01.png' },
  { title: '远方有你', singer: '月下客', plays: '128.1万', img: '/assets/art-sq-02.png' },
  { title: '山海共鸣', singer: '知弦AI', plays: '119.3万', img: '/assets/art-sq-05.png' },
]

function play(title: string, img: string) {
  store.playTrack({ id: 'discover-' + title, title, subtitle: '知弦AI · 国风', cover: img, url: '' })
  router.push('/player')
}
</script>

<template>
  <div class="disc">
    <header class="disc-head">
      <h1>发现音乐</h1>
      <p>在知弦，遇见更多好歌、好故事与好声音</p>
    </header>

    <!-- 分类 -->
    <div class="genres">
      <button
        v-for="(g, i) in genres" :key="g.label"
        class="genre" :class="{ active: genre === i }"
        @click="genre = i"
      >
        <span class="genre-ico"><ZxIcon :name="g.icon" :size="16" /></span>
        <span>{{ g.label }}</span>
      </button>
    </div>

    <!-- 精选专辑 -->
    <div class="zx-sec">
      <span class="zx-sec-title"><ZxIcon name="album" :size="15" class="ico" />精选专辑</span>
      <div class="grow" />
      <span class="more">查看更多 <ZxIcon name="right" :size="11" /></span>
    </div>
    <div class="album-row">
      <div v-for="a in albums" :key="a.title" class="album-card" @click="play(a.title, a.img)">
        <div class="album-art">
          <div class="album-img" :style="{ backgroundImage: `url(${a.img})` }" />
          <div class="album-disc" />
        </div>
        <b>{{ a.title }}</b>
        <span>{{ a.sub }}</span>
      </div>
    </div>

    <!-- 精选歌单 -->
    <div class="zx-sec">
      <span class="zx-sec-title"><ZxIcon name="list" :size="15" class="ico" />精选歌单</span>
      <div class="grow" />
      <span class="more">查看更多 <ZxIcon name="right" :size="11" /></span>
    </div>
    <div class="pl-row">
      <div v-for="p in playlists" :key="p.title" class="pl-card" @click="play(p.title, p.img)">
        <div class="pl-img" :style="{ backgroundImage: `url(${p.img})` }">
          <span class="pl-count"><ZxIcon name="play" :size="8" /> {{ p.count }}</span>
        </div>
        <b>{{ p.title }}</b>
        <span>{{ p.count }}</span>
      </div>
    </div>

    <!-- 大家都在听 -->
    <div class="zx-sec">
      <span class="zx-sec-title"><ZxIcon name="headphone" :size="15" class="ico" />大家都在听</span>
    </div>
    <div class="hot-grid">
      <div v-for="(h, i) in hot" :key="h.title" class="hot-row" @click="play(h.title, h.img)">
        <span class="hot-idx">{{ String(i + 1).padStart(2, '0') }}</span>
        <div class="hot-cover" :style="{ backgroundImage: `url(${h.img})` }" />
        <div class="hot-txt">
          <b>{{ h.title }}</b>
          <span>{{ h.singer }}</span>
        </div>
        <span class="hot-plays">{{ h.plays }}</span>
        <button class="hot-play"><ZxIcon name="play" :size="9" /></button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.disc { max-width: 1320px; }
.disc-head { padding: 4px 0 14px; }
.disc-head h1 {
  font-family: var(--zx-serif); font-size: 26px; color: #F3EAD5;
  letter-spacing: 2px; font-weight: 700;
}
.disc-head p { font-size: 12px; color: var(--zx-deep-text-3); margin-top: 6px; letter-spacing: .3px; }

/* 分类圆图标 */
.genres { display: flex; gap: 16px; flex-wrap: wrap; padding: 2px 0 6px; }
.genre {
  display: flex; flex-direction: column; align-items: center; gap: 6px;
  border: 0; background: none; cursor: pointer; color: var(--zx-deep-text-2);
  font-size: 11.5px; transition: .18s; padding: 0;
}
.genre-ico {
  width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center;
  background: rgba(255, 255, 255, .08); border: 1px solid rgba(255, 255, 255, .13);
  color: #9EC8C9; transition: .18s;
}
.genre:hover .genre-ico { border-color: rgba(201, 161, 91, .5); color: var(--zx-gold-3); transform: translateY(-2px); }
.genre.active { color: #fff; }
.genre.active .genre-ico {
  background: linear-gradient(140deg, #1D8E99, #0E6470);
  border-color: rgba(201, 161, 91, .5); color: #F3E9D2;
  box-shadow: 0 5px 16px rgba(21, 124, 136, .38);
}

/* 专辑卡 */
.album-row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
.album-card { cursor: pointer; min-width: 0; }
.album-art { position: relative; height: 108px; margin-bottom: 7px; }
.album-img {
  position: absolute; left: 0; top: 0; width: 108px; height: 108px; border-radius: 8px;
  background-size: cover; background-position: center; z-index: 2;
  box-shadow: 0 6px 18px rgba(0, 0, 0, .34);
  transition: .2s;
}
.album-card:hover .album-img { transform: translateX(-3px); }
.album-disc {
  position: absolute; right: 0; top: 8px; width: 92px; height: 92px; border-radius: 50%;
  background:
    radial-gradient(circle at center, #2A3338 0 9%, #15191C 9% 13%, transparent 13%),
    repeating-radial-gradient(circle at center, #14181B 0 1px, #21272B 1px 3px);
  box-shadow: inset 0 0 22px rgba(0, 0, 0, .6);
  z-index: 1;
}
.album-card b {
  display: block; font-size: 12.5px; color: #EAF3F1; font-weight: 500;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.album-card span { display: block; font-size: 10.5px; color: var(--zx-deep-text-3); margin-top: 2px; }

/* 歌单卡 */
.pl-row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
.pl-card { cursor: pointer; min-width: 0; }
.pl-img {
  height: 96px; border-radius: 8px; background-size: cover; background-position: center;
  position: relative; overflow: hidden; margin-bottom: 7px;
  box-shadow: 0 5px 16px rgba(0, 0, 0, .3); transition: .2s;
}
.pl-card:hover .pl-img { transform: translateY(-3px); box-shadow: 0 10px 22px rgba(0, 0, 0, .4); }
.pl-count {
  position: absolute; right: 6px; top: 6px;
  display: inline-flex; align-items: center; gap: 3px;
  padding: 1.5px 7px; border-radius: 999px; font-size: 9.5px;
  background: rgba(6, 38, 46, .7); color: #E7F1EF; backdrop-filter: blur(4px);
}
.pl-card b { display: block; font-size: 12.5px; color: #EAF3F1; font-weight: 500; }
.pl-card span { display: block; font-size: 10.5px; color: var(--zx-deep-text-3); margin-top: 2px; }

/* 大家都在听 */
.hot-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 2px 26px; }
.hot-row {
  display: flex; align-items: center; gap: 9px; padding: 6px 8px;
  border-radius: 7px; cursor: pointer; transition: .15s;
}
.hot-row:hover { background: rgba(255, 255, 255, .06); }
.hot-idx {
  width: 18px; flex: none; font-size: 11.5px; color: var(--zx-deep-text-3);
  font-variant-numeric: tabular-nums;
}
.hot-row:nth-child(-n+3) .hot-idx { color: var(--zx-gold-2); font-weight: 600; }
.hot-cover { width: 34px; height: 34px; border-radius: 5px; flex: none; background-size: cover; background-position: center; }
.hot-txt { flex: 1; min-width: 0; }
.hot-txt b { display: block; font-size: 12.5px; color: #E9F2F0; font-weight: 500; }
.hot-txt span { display: block; font-size: 10.5px; color: var(--zx-deep-text-3); margin-top: 1px; }
.hot-plays { font-size: 10.5px; color: var(--zx-deep-text-3); flex: none; }
.hot-play {
  width: 22px; height: 22px; border-radius: 50%; flex: none;
  border: 1px solid rgba(255, 255, 255, .2); background: transparent;
  color: var(--zx-deep-text-2); display: grid; place-items: center; cursor: pointer;
}
.hot-row:hover .hot-play { border-color: var(--zx-gold-2); color: var(--zx-gold-3); }

@media (max-width: 1200px) {
  .album-row, .pl-row { grid-template-columns: repeat(3, 1fr); }
  .hot-grid { grid-template-columns: 1fr; }
}
</style>
