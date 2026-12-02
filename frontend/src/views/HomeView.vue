<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import ZxIcon from '../components/common/ZxIcon.vue'

const router = useRouter()
const store = useStore()

const tools = [
  { icon: 'mic', title: '声音测评', sub: '探索你的音域与音色', path: '/voice-lab' },
  { icon: 'pen', title: 'AI 作词', sub: '从灵感到动人歌词', path: '/create' },
  { icon: 'piano', title: 'AI 作曲', sub: '生成专属旋律与和弦', path: '/create' },
  { icon: 'wave', title: '智能编曲', sub: '多风格专业配器', path: '/studio' },
  { icon: 'guitar', title: 'AI 演唱', sub: '用你的声音或 AI 声线演绎', path: '/create' },
  { icon: 'headphone', title: '音乐工作站', sub: '从创作到成品一体化', path: '/studio' },
]

const recTabs = ['推荐歌单', '适合你唱', '热门原创', '国风雅韵', '情感故事']
const recTab = ref(0)

const recCards = [
  { title: '国风新韵', plays: '28.6万', img: '/assets/art-wd-01.png' },
  { title: '山水寄情', plays: '19.4万', img: '/assets/art-wd-02.png' },
  { title: '史诗悲壮', plays: '12.7万', img: '/assets/art-wd-03.png' },
  { title: '情歌心语', plays: '36.2万', img: '/assets/art-wd-05.png' },
  { title: '思乡故园', plays: '18.9万', img: '/assets/art-wd-06.png' },
  { title: '壮志征途', plays: '15.4万', img: '/assets/art-wd-04.png' },
]

const songTabs = ['精选推荐', '最新发布', '最受欢迎']
const songTab = ref(0)

const designSongs = [
  { title: '山河远歌', tag: '原创', sub: '万里山河入我歌，风起云涌少年行。', singer: '知弦AI', style: '国风 · 史诗', dur: '04:32', heat: 96 },
  { title: '故园月', tag: '原创', sub: '一轮故园月，照我行人远。', singer: '云外清歌', style: '民歌 · 思乡', dur: '04:08', heat: 88 },
  { title: '江上听风', tag: '', sub: '风过江南水，梦回旧时舟。', singer: '知弦AI', style: '新中式 · 抒情', dur: '03:56', heat: 72 },
  { title: '战鼓长歌', tag: '', sub: '一声战鼓起，热血照山河。', singer: '知弦AI', style: '史诗 · 激昂', dur: '04:41', heat: 81 },
]

const songs = computed(() => {
  const real = store.projects || []
  if (real.length >= 2) {
    return real.slice(0, 4).map((p: any) => ({
      title: p.title || '未命名作品',
      tag: p.status === 'ready' ? '原创' : '',
      sub: `${p.topic || '自由创作'} · 知弦 AI 生成`,
      singer: '知弦AI',
      style: p.spec?.style || '国风 · 抒情',
      dur: '04:00',
      heat: 70,
    }))
  }
  return designSongs
})

const currentCover = '/assets/art-album-main.png'
const album = {
  title: '山水知音',
  sub: '知弦AI · 新国风 · 抒情',
  lyrics: '山外青山云水长，一曲弦歌寄思量，风过竹林闻旧梦，月照江心映故乡……',
  info: [
    { k: '题材', v: '山水 · 知音' },
    { k: '风格', v: '新国风 · 抒情' },
    { k: '调性', v: 'D 大调' },
    { k: 'BPM', v: '88' },
    { k: '时长', v: '03:42' },
  ],
}

function playDemo(title = '山水知音') {
  store.playTrack({
    id: 'demo-' + title,
    title,
    subtitle: '知弦AI · 新国风 · 抒情',
    cover: currentCover,
    url: '',
  })
  router.push('/player')
}

onMounted(() => { store.fetchProjects().catch(() => {}) })
</script>

<template>
  <div class="home">
    <div class="home-main">
      <!-- Banner -->
      <section class="banner">
        <div class="banner-txt">
          <h1>闻弦知意，为你成歌。</h1>
          <p>从你的声音出发，融合 AI 与音乐创作，<br />为你谱写独一无二的原创歌曲。</p>
          <div class="banner-actions">
            <button class="zx-cta" @click="router.push('/create')">
              开始创作 <ZxIcon name="right" :size="14" />
            </button>
            <button class="zx-cta-ghost" @click="router.push('/voice-lab')">
              <ZxIcon name="play" :size="11" /> 观看介绍
            </button>
          </div>
        </div>
      </section>

      <!-- 六宫格工具 -->
      <section class="tools">
        <button v-for="t in tools" :key="t.title" class="tool" @click="router.push(t.path)">
          <span class="tool-ico"><ZxIcon :name="t.icon" :size="17" /></span>
          <span class="tool-txt">
            <b>{{ t.title }}</b>
            <i>{{ t.sub }}</i>
          </span>
        </button>
      </section>

      <!-- 为你推荐 -->
      <section class="rec">
        <div class="zx-sec">
          <span class="zx-sec-title"><ZxIcon name="sparkle" :size="15" class="ico" />为你推荐</span>
          <div class="grow" />
          <div class="zx-tabs">
            <button
              v-for="(t, i) in recTabs" :key="t"
              class="zx-tab" :class="{ active: recTab === i }"
              @click="recTab = i"
            >{{ t }}</button>
            <span class="more">更多 <ZxIcon name="right" :size="11" /></span>
          </div>
        </div>

        <div class="rec-grid">
          <div
            v-for="c in recCards" :key="c.title" class="rec-card"
            @click="playDemo(c.title)"
          >
            <div class="rec-img" :style="{ backgroundImage: `url(${c.img})` }" />
            <div class="rec-shade" />
            <div class="rec-info">
              <b>{{ c.title }}</b>
              <span><ZxIcon name="headphone" :size="10" /> {{ c.plays }}</span>
            </div>
            <button class="rec-play"><ZxIcon name="play" :size="10" /></button>
          </div>
        </div>
      </section>

      <!-- 推荐歌曲 -->
      <section class="songs">
        <div class="zx-sec">
          <span class="zx-sec-title"><ZxIcon name="wave" :size="15" class="ico" />推荐歌曲</span>
          <div class="grow" />
          <div class="zx-tabs">
            <button
              v-for="(t, i) in songTabs" :key="t"
              class="zx-tab" :class="{ active: songTab === i }"
              @click="songTab = i"
            >{{ t }}</button>
          </div>
        </div>

        <table class="song-table">
          <thead>
            <tr>
              <th style="width:34px">#</th>
              <th>歌曲</th>
              <th style="width:110px">歌手</th>
              <th style="width:120px">风格</th>
              <th style="width:64px">时长</th>
              <th style="width:70px">热度</th>
              <th style="width:86px" />
            </tr>
          </thead>
          <tbody>
            <tr v-for="(s, i) in songs" :key="s.title + i">
              <td class="idx">{{ String(i + 1).padStart(2, '0') }}</td>
              <td>
                <div class="song-cell">
                  <button class="mini-play" @click="playDemo(s.title)"><ZxIcon name="play" :size="8" /></button>
                  <div class="song-cover" :style="{ backgroundImage: `url(${currentCover})` }" />
                  <div class="song-txt">
                    <div class="song-name">
                      {{ s.title }}
                      <span v-if="s.tag" class="zx-tag outline">{{ s.tag }}</span>
                    </div>
                    <div class="song-sub">{{ s.sub }}</div>
                  </div>
                </div>
              </td>
              <td class="dim">{{ s.singer }}</td>
              <td><span class="zx-tag outline">{{ s.style }}</span></td>
              <td class="dim num">{{ s.dur }}</td>
              <td>
                <span class="heat">
                  <i v-for="n in 5" :key="n" :style="{ height: Math.min(100, s.heat * (0.48 + n * 0.13)) + '%' }" />
                </span>
              </td>
              <td>
                <div class="song-ops">
                  <button title="喜欢"><ZxIcon name="heart" :size="13" /></button>
                  <button title="下载"><ZxIcon name="download" :size="13" /></button>
                  <button title="更多"><ZxIcon name="more" :size="13" /></button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>

    <!-- 右侧专辑栏 -->
    <aside class="zx-rail">
      <div class="rail-album">
        <div class="rail-cover" :style="{ backgroundImage: `url(${currentCover})` }">
          <span class="rail-stamp">原创</span>
        </div>
        <div class="rail-disc" />
      </div>

      <div class="rail-head">
        <h3>{{ album.title }}</h3>
        <span class="zx-tag gold">原创</span>
      </div>
      <p class="rail-sub">{{ album.sub }}</p>

      <div class="rail-actions">
        <button class="rail-play" @click="playDemo()"><ZxIcon name="play" :size="15" /></button>
        <button class="rail-mini liked"><ZxIcon name="heart" :size="14" /></button>
        <button class="rail-mini"><ZxIcon name="download" :size="14" /></button>
        <button class="rail-mini"><ZxIcon name="plus" :size="14" /></button>
        <button class="rail-mini"><ZxIcon name="share" :size="14" /></button>
      </div>

      <div class="rail-block">
        <div class="rail-block-title"><ZxIcon name="doc" :size="13" />歌词摘录</div>
        <p class="rail-lyric">{{ album.lyrics }}</p>
      </div>

      <div class="rail-block">
        <div class="rail-block-title"><ZxIcon name="sparkle" :size="13" />创作信息</div>
        <ul class="rail-info">
          <li v-for="it in album.info" :key="it.k">
            <span>{{ it.k }}</span>
            <b>{{ it.v }}</b>
          </li>
        </ul>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.home { display: flex; gap: 16px; align-items: flex-start; }
.home-main { flex: 1; min-width: 0; }

/* ============ Banner ============ */
.banner {
  position: relative; height: 208px; border-radius: 14px; overflow: hidden;
  background: url('/assets/banner-landscape.png') left center / cover no-repeat;
  box-shadow: 0 10px 30px rgba(0, 0, 0, .28);
}
.banner::after {
  content: ''; position: absolute; inset: 0;
  background: linear-gradient(95deg, rgba(240, 248, 246, .96) 0%, rgba(238, 247, 244, .88) 30%, rgba(232, 244, 241, .42) 52%, transparent 74%);
}
.banner-txt { position: relative; z-index: 2; padding: 30px 0 0 34px; max-width: 470px; }
.banner-txt h1 {
  font-family: var(--zx-serif); font-size: 31px; font-weight: 700;
  color: #17383F; letter-spacing: 1.5px; line-height: 1.25;
  text-shadow: 0 1px 12px rgba(255, 255, 255, .55);
}
.banner-txt p {
  margin-top: 11px; font-size: 12.5px; line-height: 1.85; color: #3F6169;
  text-shadow: 0 1px 8px rgba(255, 255, 255, .5);
}
.banner-actions { display: flex; gap: 12px; margin-top: 18px; }
.banner-actions .zx-cta-ghost { color: #1E4A52; border-color: rgba(30, 74, 82, .3); background: rgba(255, 255, 255, .5); }
.banner-actions .zx-cta-ghost:hover { background: rgba(255, 255, 255, .8); }

/* ============ 六宫格 ============ */
.tools {
  display: grid; grid-template-columns: repeat(6, 1fr); gap: 9px; margin-top: 13px;
}
.tool {
  display: flex; align-items: center; gap: 9px; padding: 11px 12px;
  border-radius: 10px; cursor: pointer; text-align: left;
  background: rgba(255, 255, 255, .09);
  border: 1px solid rgba(255, 255, 255, .11);
  transition: .18s; min-width: 0; backdrop-filter: blur(6px);
}
.tool:hover { background: rgba(255, 255, 255, .16); border-color: rgba(201, 161, 91, .45); transform: translateY(-2px); }
.tool-ico {
  width: 34px; height: 34px; border-radius: 50%; flex: none;
  display: grid; place-items: center; color: #8FE0E2;
  background: rgba(21, 124, 136, .28); border: 1px solid rgba(45, 168, 176, .34);
}
.tool-txt { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.tool-txt b { font-size: 12.5px; color: #EAF3F1; white-space: nowrap; }
.tool-txt i {
  font-style: normal; font-size: 9.5px; color: var(--zx-deep-text-3);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

/* ============ 推荐卡 ============ */
.rec-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.rec-card {
  position: relative; aspect-ratio: 168 / 96; border-radius: 10px; overflow: hidden;
  cursor: pointer; transition: .2s;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .22);
}
.rec-card:hover { transform: translateY(-3px); box-shadow: 0 10px 24px rgba(0, 0, 0, .34); }
.rec-img { position: absolute; inset: 0; background-size: cover; background-position: center; }
.rec-shade {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(6, 38, 46, 0) 34%, rgba(6, 38, 46, .82) 100%);
}
.rec-info { position: absolute; left: 10px; bottom: 8px; right: 34px; z-index: 2; }
.rec-info b { display: block; font-size: 12.5px; color: #F3F9F7; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rec-info span {
  display: inline-flex; align-items: center; gap: 3px;
  font-size: 10px; color: rgba(233, 242, 240, .72); margin-top: 2px;
}
.rec-play {
  position: absolute; right: 8px; bottom: 8px; width: 22px; height: 22px; z-index: 2;
  border-radius: 50%; border: 0; cursor: pointer; display: grid; place-items: center;
  background: rgba(255, 255, 255, .9); color: var(--zx-deep-2); transition: .16s;
}
.rec-play:hover { background: var(--zx-gold-2); transform: scale(1.1); }

/* ============ 歌曲表 ============ */
.songs { margin-bottom: 8px; }
.song-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.song-table thead th {
  text-align: left; font-weight: 400; font-size: 11.5px; padding: 6px 8px;
  color: var(--zx-deep-text-3); border-bottom: 1px solid rgba(255, 255, 255, .07);
}
.song-table tbody td { padding: 5px 8px; border-bottom: 1px solid rgba(255, 255, 255, .045); }
.song-table tbody tr:hover { background: rgba(255, 255, 255, .05); }
.idx { color: var(--zx-deep-text-3); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.song-cell { display: flex; align-items: center; gap: 9px; }
.mini-play {
  width: 20px; height: 20px; border-radius: 50%; border: 1px solid rgba(255, 255, 255, .24);
  background: transparent; color: var(--zx-deep-text-2); display: grid; place-items: center;
  cursor: pointer; flex: none; transition: .15s;
}
.mini-play:hover { border-color: var(--zx-gold-2); color: var(--zx-gold-3); }
.song-cover {
  width: 34px; height: 34px; border-radius: 5px; flex: none;
  background-size: cover; background-position: center;
}
.song-txt { min-width: 0; }
.song-name { font-size: 13px; color: #EDF5F3; display: flex; align-items: center; gap: 6px; }
.song-name .zx-tag { font-size: 9.5px; padding: 1px 5px; }
.song-sub {
  font-size: 10.5px; color: var(--zx-deep-text-3); margin-top: 2px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 320px;
}
.dim { color: var(--zx-deep-text-2); font-size: 12px; }
.num { font-variant-numeric: tabular-nums; }
.heat { display: inline-flex; align-items: flex-end; gap: 2px; height: 16px; }
.heat i { width: 3px; border-radius: 1px; background: linear-gradient(180deg, #7FD3D6, #1B8F9A); opacity: .85; }

.song-ops { display: flex; align-items: center; gap: 4px; }
.song-ops button {
  width: 22px; height: 22px; border: 0; border-radius: 50%; background: none;
  color: var(--zx-deep-text-3); display: grid; place-items: center; cursor: pointer;
}
.song-ops button:hover { color: var(--zx-gold-3); background: rgba(255, 255, 255, .08); }

/* ============ 右栏 ============ */
.zx-rail {
  width: var(--zx-rail-w); flex: none; padding: 16px 14px;
  border-radius: 14px;
  background: linear-gradient(180deg, rgba(255, 255, 255, .085), rgba(255, 255, 255, .045));
  border: 1px solid rgba(255, 255, 255, .1);
  backdrop-filter: blur(12px);
}
.rail-album { position: relative; height: 132px; margin-bottom: 12px; }
.rail-cover {
  position: absolute; left: 0; top: 0; width: 108px; height: 132px; border-radius: 8px;
  background-size: cover; background-position: center;
  box-shadow: 0 8px 22px rgba(0, 0, 0, .4); z-index: 2;
  display: flex; align-items: center; justify-content: center;
}
.rail-cover-txt {
  font-family: var(--zx-serif); font-size: 17px; color: #F5EEDC;
  text-align: center; line-height: 1.5; letter-spacing: 3px;
  text-shadow: 0 2px 8px rgba(0, 0, 0, .6);
}
.rail-stamp {
  position: absolute; right: 7px; bottom: 8px; width: 15px; height: 15px;
  display: grid; place-items: center; border-radius: 2px;
  background: var(--zx-cinnabar); color: #FBEFE6; font-size: 9px; font-family: var(--zx-serif);
}
.rail-disc {
  position: absolute; right: 6px; top: 14px; width: 104px; height: 104px; border-radius: 50%;
  background:
    radial-gradient(circle at center, #2A3338 0 8%, #171D21 8% 12%, transparent 12%),
    repeating-radial-gradient(circle at center, #15191C 0 1px, #23292D 1px 3px);
  box-shadow: 0 8px 22px rgba(0, 0, 0, .45), inset 0 0 30px rgba(0, 0, 0, .6);
  z-index: 1;
}
.rail-head { display: flex; align-items: center; gap: 7px; }
.rail-head h3 { font-size: 17px; font-family: var(--zx-serif); color: #F4EBD8; letter-spacing: 1px; }
.rail-sub { font-size: 11.5px; color: var(--zx-deep-text-3); margin-top: 4px; }

.rail-actions { display: flex; align-items: center; gap: 8px; margin: 12px 0 4px; }
.rail-play {
  width: 38px; height: 38px; border-radius: 50%; border: 0; cursor: pointer;
  display: grid; place-items: center; color: #16323A;
  background: linear-gradient(140deg, #F3E3BC, #C9A15B);
  box-shadow: 0 4px 14px rgba(201, 161, 91, .38);
}
.rail-play:hover { transform: scale(1.06); }
.rail-mini {
  width: 30px; height: 30px; border-radius: 50%; cursor: pointer;
  border: 1px solid rgba(255, 255, 255, .18);
  background: rgba(255, 255, 255, .06); color: var(--zx-deep-text-2);
  display: grid; place-items: center; transition: .15s;
}
.rail-mini:hover { color: var(--zx-gold-3); border-color: var(--zx-gold-line); }
.rail-mini.liked { color: var(--zx-cinnabar); }

.rail-block { margin-top: 16px; padding-top: 13px; border-top: 1px solid rgba(255, 255, 255, .08); }
.rail-block-title {
  display: flex; align-items: center; gap: 6px;
  font-size: 12.5px; color: #D9E6E3; font-weight: 600; margin-bottom: 8px;
}
.rail-lyric { font-size: 11.5px; line-height: 1.95; color: var(--zx-deep-text-2); font-family: var(--zx-serif); }
.rail-info li {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 11.5px; padding: 3.5px 0;
}
.rail-info span { color: var(--zx-deep-text-3); }
.rail-info b { color: #DCE9E6; font-weight: 500; }

@media (max-width: 1400px) {
  .tools { grid-template-columns: repeat(3, 1fr); }
  .rec-grid { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 1180px) {
  .banner { height: 188px; }
  .banner-txt h1 { font-size: 26px; }
}
</style>
