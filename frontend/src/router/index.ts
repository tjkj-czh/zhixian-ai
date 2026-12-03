import { createRouter, createMemoryHistory, type RouteRecordRaw } from 'vue-router'
import EngineLayout from '../components/EngineLayout.vue'
import { useAuthStore } from '../stores/auth'

type Level = 'public' | 'user' | 'admin'

/** 页面清单与原型 names / ZX_PAGE_LEVEL 完全一致；URL 仍是 #home 形式，不改变用户地址 */
const PAGES: Array<[string, string, Level]> = [
  ['home', '首页', 'public'],
  ['explore', '音乐发现', 'public'],
  ['landing', '品牌首页', 'public'],
  ['home-compact', '精简首页', 'public'],
  ['discover', '作品广场', 'public'],
  ['search', '搜索结果', 'public'],
  ['player', '音乐播放', 'public'],
  ['player-night', '沉浸播放', 'public'],
  ['voice', '声音实验室', 'user'],
  ['test', '音域测试', 'user'],
  ['report', '声音分析报告', 'user'],
  ['recommend', '寻音 · 歌曲推荐', 'user'],
  ['create', '子期 · AI 创作', 'user'],
  ['create-chat', '与子期对话', 'user'],
  ['plan', '创作方案', 'user'],
  ['lyrics', 'AI 作词', 'user'],
  ['compose', 'AI 作曲', 'user'],
  ['arrange', '智能编曲', 'user'],
  ['sing', 'AI 演唱', 'user'],
  ['studio', '音乐工作站', 'user'],
  ['projects', '我的作品', 'user'],
  ['library', '音乐库', 'user'],
  ['favorites', '我的收藏', 'user'],
  ['albums', '我的专辑', 'user'],
  ['history', '最近播放', 'user'],
  ['playlist', '我的歌单', 'user'],
  ['profile', '个人中心', 'user'],
  ['member', '会员中心', 'user'],
  ['admin', '运营总览', 'admin'],
  ['users', '用户管理', 'admin'],
  ['models', '模型管理', 'admin'],
  ['agents', '智能体管理', 'admin'],
  ['tasks', '任务监控', 'admin'],
  ['gpu', 'GPU 资源', 'admin'],
  ['rights', '授权管理', 'admin'],
  ['billing', '财务与成本', 'admin'],
  ['sys', '系统设置', 'admin'],
]

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/home' },
  ...PAGES.map<RouteRecordRaw>(([page, title, level]) => ({
    path: '/' + page,
    name: page,
    // 真实页面组件：所有路由共用 EngineLayout，切换时实例复用，
    // 由引擎在同一 #app 容器内按 hash 重绘，视觉与原型逐字一致。
    component: EngineLayout,
    props: { page, title },
    meta: {
      page,
      title,
      requiresAuth: level !== 'public',
      requiresAdmin: level === 'admin',
    },
  })),
  { path: '/:pathMatch(.*)*', redirect: '/home' },
]

const router = createRouter({
  history: createMemoryHistory(),
  routes,
})

/**
 * 权限守卫：Vue 层只做导航元信息同步，不阻断路由。
 *
 * 真实授权由后端统一认证依赖完成；前端展示层的页面门禁由派生引擎的
 * ZX_PAGE_LEVEL 与登录弹窗接管（视觉 1:1）。前端角色缓存不作为授权依据，
 * 因此这里不因 user.role 或登录态 return false，避免与引擎门禁产生双重拦截
 * 导致白屏或重复弹窗。accessState 仅记录到 meta 供组件展示使用。
 */
router.beforeEach((to) => {
  const auth = useAuthStore()
  to.meta.accessState = to.meta.requiresAdmin
    ? (auth.isAdmin ? 'allowed' : 'admin-required')
    : (to.meta.requiresAuth && !auth.isLoggedIn ? 'login-required' : 'allowed')
  return true
})

export { PAGES, routes }
export default router
