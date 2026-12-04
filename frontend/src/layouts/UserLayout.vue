<script setup lang="ts">
import { computed, watch, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import ZIcon from '../components/ZIcon.vue'
import FontPanel from '../components/FontPanel.vue'
import GateView from '../views/GateView.vue'
import { useAuthStore, PERSONAL_PAGES } from '../stores/auth'
import { PAGES, searchText, activeNavOf, np } from '../stores/catalog'
import {
  song, playing, playerOpen, position, duration, volume, localAudio,
  toggle, prevTrack, nextTrack, dismissPlayer, seek, setVolume, restart, repeatToggle,
} from '../stores/player'
import { dialog, openFontPanel, toast, zBtn } from '../stores/ui'

/**
 * 客户端布局（引擎 v2render 的 Vue 原位移植）。
 * 最终 DOM 与原型逐字一致：#app > .z-app > header.z-top + aside.z-side + main.z-main (+ footer.z-playerbar)。
 * 页面内容由嵌套 RouterView 渲染进 <main class="z-main">。
 */

const auth = useAuthStore()
const route = useRoute()
const page = computed(() => String(route.name || 'home'))

const dark = computed(() => !['explore', 'search', 'profile', 'landing', 'library', 'favorites', 'albums', 'history'].includes(page.value))
// 引擎 v2render：workbench = !v2pages[page] —— 不在 v2 专属页面表内的路由走
// workbenchContent() 外壳，.z-app 需挂 z-workbench-shell（布局网格与 .zx-workbench
// :before 的 hero 背景绘制都依赖该类，缺失会导致工作台系页面整页背景缺失）。
const V2_PAGES = new Set([
  'create', 'home-compact', 'home', 'explore', 'landing', 'library', 'favorites',
  'albums', 'history', 'discover', 'playlist', 'player', 'player-night', 'search', 'profile',
])
const workbench = computed(() => !V2_PAGES.has(page.value))
const sideKind = computed(() =>
  page.value === 'explore' ? 'light'
    : ['library', 'favorites', 'albums', 'history'].includes(page.value) ? 'library'
      : page.value.startsWith('player') ? 'player'
        : 'normal')
const showBar = computed(() => playerOpen.value && !page.value.startsWith('player'))

/** 权限边界（P0-03）：URL 不变，未授权时整个布局被门禁页替代（与引擎门禁分支一致）。
 *  引导期（bootstrap 进行中）渲染空白占位，避免门禁闪烁并误触登录弹窗（引擎启动时同步读会话，无此间隙）。 */
const allowed = computed(() => {
  const level = route.meta.level as string | undefined
  if (!level || level === 'public') return true
  if (level === 'user') return auth.isLoggedIn
  return true
})

/* ===== 文档级副作用（原型 render() 内的 title 与 body class） ===== */
// 依赖 allowed：门禁页（GateView）会改写 title / 移除 zx-reference / 删除 zxVuePage 标记，
// 授权翻转后布局必须重新应用这三项，否则登录后页面丢失基础样式标记
watch(() => [page.value, allowed.value, auth.ready] as const, ([p, layoutAllowed, ready]) => {
  if (ready && !layoutAllowed) return
  document.title = (PAGES[p] || '知弦') + ' · 知弦'
  document.body.classList.toggle('zx-reference', true)
  // 标记当前页面由正式 Vue 渲染（全局控件行为据此接管）
  document.body.dataset.zxVuePage = String(p)
}, { immediate: true, flush: 'post' })
onBeforeUnmount(() => { delete document.body.dataset.zxVuePage })

/* ===== 顶部导航（v2mainNav / activeRoute） ===== */
const MAIN_NAV: Array<[string, string, string]> = [
  ['home', '首页', 'home'], ['create', 'AI创作', 'music'], ['voice', '声音测评', 'wave'],
  ['library', '音乐库', 'music'], ['discover', '作品广场', 'grid'], ['studio', '创作工具', 'studio'],
]
const activeNav = computed(() => activeNavOf(page.value))

/* ===== 侧栏（v2sidebar） ===== */
const SIDEBAR_ITEMS: Record<string, Array<[string, string, string]>> = {
  library: [['library', '全部音乐', 'music'], ['favorites', '我的收藏', 'heart'], ['playlist', '我的歌单', 'list'], ['albums', '我的专辑', 'grid'], ['history', '最近播放', 'clock']],
  player: [['library', '我的音乐', 'music'], ['albums', '我的专辑', 'grid'], ['projects', '创作工程', 'pen'], ['favorites', '收藏喜欢', 'heart'], ['history', '播放历史', 'clock']],
  normal: [['home', '首页', 'home'], ['create', 'AI创作', 'music'], ['voice', '声音测评', 'mic'], ['library', '我的音乐', 'folder'], ['favorites', '我的收藏', 'heart'], ['history', '最近播放', 'clock']],
  light: [['explore', '音乐发现', 'home'], ['library', '我的音乐', 'music'], ['create', 'AI创作工坊', 'spark'], ['voice', '声音测评', 'mic'], ['lyrics', 'AI作词', 'pen'], ['compose', 'AI作曲', 'music'], ['arrange', '智能编曲', 'sliders'], ['sing', 'AI演唱', 'mic'], ['studio', '音乐工作站', 'wave'], ['projects', '我的作品', 'folder'], ['favorites', '我的收藏', 'heart'], ['history', '最近播放', 'clock'], ['playlist', '我的歌单', 'list']],
}
const sideItems = computed(() => {
  const items = SIDEBAR_ITEMS[sideKind.value] || SIDEBAR_ITEMS.normal
  return items.filter((x) => !PERSONAL_PAGES.has(x[0]) || auth.canSee(x[0]))
})
const sideActive = computed(() => (sideKind.value === 'library' ? page.value : activeNav.value))
const SIDE_PLAYLISTS = ['山水心歌', '思乡记', '国风精选', '原创作品']
const SIDE_PLAYLIST_COUNTS = [12, 18, 26, 8]

/* ===== 顶部用户区块 ===== */
const userTitle = computed(() => auth.user ? (auth.user.display_name || auth.user.username) : '')
const headerQuery = computed(() => (page.value === 'search' ? searchText.value : ''))

function onSearchSubmit(e: Event) {
  const input = (e.target as HTMLFormElement).querySelector('input')
  searchText.value = (input?.value || '').trim()
  if (page.value !== 'search') location.hash = 'search'
}
function onLoginClick() {
  if (auth.isLoggedIn) { toast('已登录：' + (auth.user!.display_name || auth.user!.username)); return }
  auth.openAuthDialog('login')
}

/* ===== 播放器条（v2bar） ===== */
const fmt = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const nowPlayingName = computed(() => localAudio.value?.name || '本地音频')
const seekMax = computed(() => (duration.value !== null ? duration.value : 0))
const timeText = computed(() => fmt(position.value))
const durText = computed(() => (duration.value !== null ? fmt(duration.value) : '--:--'))

/* ===== 装饰波形（v2wave，确定性计算，输出与原型一致） ===== */
function waveRects(n: number, seed: number) {
  return Array.from({ length: n }, (_, i) => {
    const h = 2 + Math.abs(Math.sin(i * 0.43 + seed) * Math.cos(i * 0.14 + seed)) * (8 + 26 * Math.exp(-Math.pow((i - n * 0.27) / (n * 0.17), 2)))
    return {
      x: +(i * 400 / n).toFixed(6),
      y: +(24 - h / 2).toFixed(6),
      w: +Math.max(0.8, 400 / n - 1.4).toFixed(6),
      h: +h.toFixed(6),
      fill: i < n * 0.4 ? '#e8c783' : '#79c7cb',
    }
  })
}
</script>

<template>
  <!-- 认证引导中：空白占位（bootstrap 完成后按权限渲染门禁或布局） -->
  <div v-if="!auth.ready" id="app" class="zx-engine-host"></div>
  <!-- 未登录/权限不足：渲染门禁页（无客户端外壳，与引擎门禁分支 DOM 一致） -->
  <GateView v-else-if="!allowed" />
  <template v-else>
  <div id="app" class="zx-engine-host">
    <div
      class="z-app"
      :class="[`z-${page}`, workbench ? 'z-workbench-shell' : '', showBar ? 'has-player' : 'no-player', dark ? 'z-dark' : 'z-light']"
      :data-song="song % 6"
      :data-route="page"
    >
      <header class="z-top">
        <a class="z-brand" href="#home"><img src="/assets/logo-gold.png" alt="知弦"></a>
        <nav>
          <a v-for="[p, t, i] in MAIN_NAV" :key="p" :href="'#' + p" :class="{ on: activeNav === p }">
            <ZIcon :n="i" /><span>{{ t }}</span>
          </a>
        </nav>
        <div class="z-top-right">
          <form class="z-searchbox" id="v2search" @submit.prevent="onSearchSubmit">
            <ZIcon n="search" /><input id="v2query" aria-label="搜索音乐" placeholder="搜索歌曲、歌单、创作者..." :value="headerQuery">
          </form>
          <div class="z-view-switch" tabindex="0" aria-label="切换页面布局">
            <span>布局<i class="zx-caret"></i></span>
            <div>
              <a href="#home">深青首页</a>
              <a href="#home-compact">精简首页</a>
              <a href="#explore">浅色探索</a>
              <a href="#landing">品牌首页</a>
              <a href="#player-night">沉浸播放</a>
              <a v-if="auth.isLoggedIn" href="#member">会员中心</a>
              <a v-if="auth.isLoggedIn && auth.isAdmin" href="#admin">运营后台</a>
              <button class="zx-font-switch" type="button" aria-label="切换全站字体" @click.stop="openFontPanel($event.currentTarget as HTMLElement)">
                <span class="zx-font-icon">文</span><span>字体</span><span class="zx-font-cur" id="zxFontCur">霞鹜文楷</span><span class="zx-font-caret zx-caret"></span>
              </button>
            </div>
          </div>
          <button class="z-plain" aria-label="消息通知" @click="dialog('消息通知', '<p>暂无通知（原型）。</p>')"><ZIcon n="bell" /></button>
          <template v-if="auth.isLoggedIn">
            <div class="z-top-user">
              <a class="z-avatar" href="#profile" aria-label="个人中心" :title="userTitle"><img class="" src="/assets/profile-avatar.webp" alt=""></a>
              <div class="z-user-menu">
                <button type="button" class="z-user-caret" aria-label="账号与后台菜单"><i class="zx-caret"></i></button>
                <div class="z-user-dropdown">
                  <a href="#profile">个人中心</a>
                  <a href="#member">会员中心</a>
                  <a v-if="auth.isAdmin" href="#admin">运营后台</a>
                  <hr>
                  <button type="button" @click="auth.logout()">退出登录</button>
                </div>
              </div>
            </div>
          </template>
          <button v-else type="button" class="pill" @click="onLoginClick">登录 / 注册</button>
        </div>
      </header>

      <aside class="z-side" :class="`z-side-${sideKind}`">
        <h4 v-if="sideKind === 'library'">音乐库</h4>
        <nav>
          <a v-for="[p, t, i] in sideItems" :key="p + t" :href="'#' + p" :class="{ on: sideActive === p }">
            <ZIcon :n="i" /><span>{{ t }}</span>
          </a>
        </nav>
        <div class="z-sep"></div>
        <template v-if="sideKind === 'library'">
          <template v-if="auth.isLoggedIn">
            <h4>创作作品</h4>
            <nav>
              <a href="#projects"><ZIcon n="music" /><span>我的原创</span></a>
              <a href="#projects"><ZIcon n="spark" /><span>AI生成作品</span></a>
              <a href="#projects"><ZIcon n="folder" /><span>草稿箱</span></a>
            </nav>
          </template>
        </template>
        <template v-else-if="sideKind === 'player'">
          <nav v-if="auth.isLoggedIn">
            <a href="#voice"><ZIcon n="mic" /><span>我的声音</span></a>
            <a href="#profile"><ZIcon n="user" /><span>个人资料</span></a>
            <a href="#profile"><ZIcon n="settings" /><span>系统设置</span></a>
          </nav>
        </template>
        <template v-else-if="sideKind === 'normal'">
          <template v-if="auth.isLoggedIn">
            <div class="z-side-title">我的歌单 <button class="z-plain" aria-label="新建歌单" @click="dialog('新建歌单', '<input id=&quot;playlistName&quot; placeholder=&quot;歌单名称&quot;>' + zBtn('保存', 'playlist-save', 'check', 'primary'))"><ZIcon n="plus" /></button></div>
            <a v-for="(t, i) in SIDE_PLAYLISTS" :key="t" class="z-side-list" href="#playlist">
              <img class="" :src="`/assets/related${i}.webp`" alt=""><span>{{ t }}<small>{{ SIDE_PLAYLIST_COUNTS[i] }}首</small></span>
            </a>
          </template>
        </template>
        <div class="z-side-art"></div>
      </aside>

      <main class="z-main">
        <RouterView />
      </main>

      <footer v-if="showBar" class="z-playerbar" aria-label="正在播放">
        <div class="z-now">
          <div class="z-local-cover"><ZIcon n="music" /></div>
          <div class="z-playing-title">
            <b :data-tip="nowPlayingName">{{ nowPlayingName }}</b>
            <small>本地音频 · 试听</small>
          </div>
        </div>
        <div class="z-transport">
          <button class="z-plain" aria-label="回到开头" @click="restart()"><ZIcon n="prev" /></button>
          <button class="z-play" aria-label="播放/暂停" @click="toggle()"><ZIcon :n="playing ? 'pause' : 'play'" /></button>
          <button class="z-plain" aria-label="单曲循环" @click="repeatToggle()"><ZIcon n="clock" /></button>
        </div>
        <div class="z-seek">
          <svg class="z-wave" viewBox="0 0 400 48" preserveAspectRatio="none" aria-hidden="true">
            <rect v-for="(r, i) in waveRects(72, 2)" :key="i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" :fill="r.fill" />
          </svg>
          <input id="seek" type="range" :min="0" :max="seekMax" :value="position" aria-label="播放进度" @input="seek(Number(($event.target as HTMLInputElement).value))">
          <small><span id="time">{{ timeText }}</span> / <span id="duration">{{ durText }}</span></small>
        </div>
        <div class="z-vol">
          <ZIcon n="volume" /><input id="volume" type="range" min="0" max="100" :value="volume" aria-label="音量" @input="setVolume(Number(($event.target as HTMLInputElement).value))">
          <button class="z-plain z-dismiss" aria-label="关闭播放器" data-tip="关闭播放器" @click="dismissPlayer()"><ZIcon n="close" /></button>
        </div>
      </footer>
    </div>
  </div>
  </template>
  <FontPanel />
</template>
