import { createRouter, createMemoryHistory, type RouteRecordRaw } from 'vue-router'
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
    component: { render: () => null },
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

// 权限守卫：未登录 / 非管理员一律拒绝进入对应路由记录（页面侧由引擎的 ZX_PAGE_LEVEL 同步拦截）
router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isLoggedIn) return false
  if (to.meta.requiresAdmin && !auth.isAdmin) return false
  return true
})

export { PAGES, routes }
export default router
