import { createRouter, type RouteRecordRaw, type RouterHistory } from 'vue-router'
import type { Component } from 'vue'
import UserLayout from '../layouts/UserLayout.vue'
import AdminLayout from '../layouts/AdminLayout.vue'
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
import VoiceView from '../views/voice/VoiceView.vue'
import RangeTestView from '../views/voice/RangeTestView.vue'
import VoiceReportView from '../views/voice/VoiceReportView.vue'
import RecommendView from '../views/voice/RecommendView.vue'
import CreateView from '../views/create/CreateView.vue'
import CreateChatView from '../views/create/CreateChatView.vue'
import PlanView from '../views/create/PlanView.vue'
import LyricsView from '../views/create/LyricsView.vue'
import ComposeView from '../views/create/ComposeView.vue'
import ArrangeView from '../views/create/ArrangeView.vue'
import SingView from '../views/create/SingView.vue'
import StudioView from '../views/create/StudioView.vue'
import ProjectsView from '../views/ProjectsView.vue'
import MemberView from '../views/MemberView.vue'
import AdminView from '../views/admin/AdminView.vue'
import { disposeVoiceResources } from '../stores/voiceLab'
import { useAuthStore } from '../stores/auth'
import { markRaw } from 'vue'

/**
 * 正式 Vue Router：真实导航 + 权限边界（P0-03）。
 * 全部 37 条路由均由真实 Vue 组件渲染；原型业务引擎已退出正式运行链路（P0-01）。
 *
 * URL 兼容：原站 hash 形如 `#home`（无斜杠），自定义 History 保证
 * 读 `#home` / 写回 `#home`，用户书签与旧链接保持原样。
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
  voice: { view: VoiceView, level: 'user' },
  test: { view: RangeTestView, level: 'user' },
  report: { view: VoiceReportView, level: 'user' },
  recommend: { view: RecommendView, level: 'user' },
  create: { view: CreateView, level: 'user' },
  'create-chat': { view: CreateChatView, level: 'user' },
  plan: { view: PlanView, level: 'user' },
  lyrics: { view: LyricsView, level: 'user' },
  compose: { view: ComposeView, level: 'user' },
  arrange: { view: ArrangeView, level: 'user' },
  sing: { view: SingView, level: 'user' },
  studio: { view: StudioView, level: 'user' },
  projects: { view: ProjectsView, level: 'user' },
  member: { view: MemberView, level: 'user' },
}

const ADMIN_VIEWS = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']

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
  // 运营后台：独立旧皮肤布局，管理员权限（与引擎 admin 分支一致）
  ...ADMIN_VIEWS.map((name) => ({
    path: '/' + name,
    name,
    component: AdminLayout,
    children: [{ path: '', name: name + '-view', component: AdminView }],
    meta: { level: 'admin' as Level, gateLevel: 'admin', gatePage: name },
  })),
  { path: '/:pathMatch(.*)*', redirect: '/home' },
]

const router = createRouter({
  history: createZxHashHistory(),
  routes,
  scrollBehavior: () => ({ left: 0, top: 0 }),
})

router.beforeEach(async (to, from) => {
  // Direct links keep the existing access screen. In-app navigation waits on the current page.
  if (!from.name || to.meta.level !== 'user') return
  const auth = useAuthStore()
  if (auth.isLoggedIn) return
  const modal = auth.openAuthDialog()
  if (modal?.open) await new Promise<void>((resolve) => modal.addEventListener('close', () => resolve(), { once: true }))
  return auth.isLoggedIn
})

router.afterEach((to, from, failure) => {
  if (!failure && from.name !== to.name) disposeVoiceResources()
})

export default router
