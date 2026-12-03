import { createRouter, type RouteRecordRaw, type RouterHistory } from 'vue-router'
import type { Component } from 'vue'
import UserLayout from '../layouts/UserLayout.vue'
import EngineLayout from '../components/EngineLayout.vue'
import HomeView from '../views/HomeView.vue'
import ExploreView from '../views/ExploreView.vue'
import LandingView from '../views/LandingView.vue'
import CompactView from '../views/CompactView.vue'
import DiscoverView from '../views/DiscoverView.vue'
import SearchView from '../views/SearchView.vue'
import ProfileView from '../views/ProfileView.vue'
import LibraryView from '../views/LibraryView.vue'
import PlaylistView from '../views/PlaylistView.vue'
import PlayerView from '../views/PlayerView.vue'
import GateView from '../views/GateView.vue'
import { markRaw } from 'vue'

/**
 * 正式 Vue Router：真实导航 + 权限边界（P0-03）。
 *
 * URL 兼容：原站 hash 形如 `#home`（无斜杠），自定义 History 保证
 * 读 `#home` / 写回 `#home`，用户书签与引擎页面链接保持原样。
 */

/* ===== 自定义 hash History（no-slash）===== */
const ZX_ALIAS: Record<string, string> = {
  community: 'discover', 'voice-lab': 'voice', ziqi: 'create',
  works: 'projects', 'my-music': 'library', account: 'profile',
}
const KNOWN_PAGES = new Set([
  'home', 'explore', 'landing', 'home-compact', 'discover', 'search', 'profile',
  'library', 'favorites', 'albums', 'history', 'playlist', 'player', 'player-night',
  'create', 'create-chat', 'voice', 'test', 'report', 'recommend', 'plan', 'lyrics',
  'compose', 'arrange', 'sing', 'studio', 'projects', 'member',
  'admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys',
])

function normalizeHash(): string {
  let h = location.hash.slice(1)
  if (!h || h === '/') h = (document.body.dataset.defaultPage as string) || 'home'
  h = ZX_ALIAS[h] || h
  if (!KNOWN_PAGES.has(h)) h = 'home' // 无效路由兜底（P0-03）
  return '/' + h
}

function createZxHashHistory(): RouterHistory {
  let currentLocation = normalizeHash()
  const listeners: Array<(to: string, from: string, info: any) => void> = []

  const toHashPath = (to: unknown): string => {
    const p = typeof to === 'string' ? to : String((to as { fullPath?: string })?.fullPath ?? to)
    return p.startsWith('/') ? p.slice(1) : p
  }

  function onEvent() {
    const to = normalizeHash()
    if (to === currentLocation) return
    const from = currentLocation
    currentLocation = to
    listeners.forEach((l) => l(to, from, { type: 3, direction: 'forward', delta: undefined }))
  }
  window.addEventListener('hashchange', onEvent)
  window.addEventListener('popstate', onEvent)

  return {
    get base() { return '' },
    get location() { return currentLocation },
    get state() { return window.history.state },
    listen(cb: (to: string, from: string, info: any) => void) {
      listeners.push(cb)
      return () => {
        const i = listeners.indexOf(cb)
        if (i > -1) listeners.splice(i, 1)
      }
    },
    push(to: string | { fullPath?: string }) {
      const h = toHashPath(to)
      if (location.hash.slice(1) === h) return
      location.hash = h
      currentLocation = normalizeHash()
    },
    replace(to: string | { fullPath?: string }) {
      const h = toHashPath(to)
      const url = location.pathname + location.search + '#' + h
      window.history.replaceState(window.history.state, '', url)
      currentLocation = normalizeHash()
    },
    go(delta: number) {
      window.history.go(delta)
    },
    destroy() {
      window.removeEventListener('hashchange', onEvent)
      window.removeEventListener('popstate', onEvent)
    },
    createHref(to: string | { fullPath?: string }) {
      return '#' + toHashPath(to)
    },
  }
}

/* ===== 页面级权限（与原型 ZX_PAGE_LEVEL 一致）===== */
type Level = 'public' | 'user' | 'admin'
const VIEWS: Record<string, { view: Component; level: Level }> = {
  home: { view: HomeView, level: 'public' },
  explore: { view: ExploreView, level: 'public' },
  landing: { view: LandingView, level: 'public' },
  'home-compact': { view: CompactView, level: 'public' },
  discover: { view: DiscoverView, level: 'public' },
  search: { view: SearchView, level: 'public' },
  player: { view: PlayerView, level: 'public' },
  'player-night': { view: PlayerView, level: 'public' },
  library: { view: LibraryView, level: 'public' },
  favorites: { view: LibraryView, level: 'user' },
  albums: { view: LibraryView, level: 'user' },
  history: { view: LibraryView, level: 'user' },
  playlist: { view: PlaylistView, level: 'user' },
  profile: { view: ProfileView, level: 'user' },
}

/** 过渡期引擎渲染页面（声音实验室 / 创作链 / 管理后台 / 会员中心） */
const ENGINE_PAGES = [
  'create', 'create-chat', 'voice', 'test', 'report', 'recommend', 'plan',
  'lyrics', 'compose', 'arrange', 'sing', 'studio', 'projects', 'member',
  'admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys',
]

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/home' },
  {
    path: '/',
    component: UserLayout,
    children: Object.entries(VIEWS).map(([name, { view, level }]) => ({
      path: name,
      name,
      component: markRaw(view),
      // 沉浸播放器复用 PlayerView，以 night 属性切换变体（与引擎 v2player(true) 一致）
      props: name === 'player-night' ? { night: true } : undefined,
      meta: { level, gatePage: name },
    })),
  },
  // 过渡期：尚未迁移的页面由引擎渲染（P0-01 迁移完成后移除）
  ...ENGINE_PAGES.map((name) => ({
    path: '/' + name,
    name,
    component: EngineLayout,
    meta: { engine: true },
  })),
  { path: '/:pathMatch(.*)*', redirect: '/home' },
]

const router = createRouter({
  history: createZxHashHistory(),
  routes,
  scrollBehavior: () => ({ left: 0, top: 0 }),
})

export default router
