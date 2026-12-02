import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { getToken } from '../api'

/**
 * meta.theme:
 *   'dark'  —— 深青山水沉浸页（首页 / 发现 / 播放）
 *   'light' —— 月白宣纸功能页（音乐库 / 歌单 / 个人中心 / 创作 / 测评）
 */
const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/home' },
  { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'), meta: { public: true, title: '登录' } },

  // ===== 用户端 =====
  { path: '/home', name: 'home', component: () => import('../views/HomeView.vue'), meta: { title: '音乐发现', theme: 'dark' } },
  { path: '/community', name: 'community', component: () => import('../views/CommunityView.vue'), meta: { title: '发现音乐', theme: 'dark' } },
  { path: '/player', name: 'player', component: () => import('../views/PlayerView.vue'), meta: { title: '正在播放', theme: 'dark' } },
  { path: '/search', name: 'search', component: () => import('../views/SearchView.vue'), meta: { title: '搜索结果', theme: 'dark' } },

  { path: '/voice-lab', name: 'voice-lab', component: () => import('../views/VoiceLabView.vue'), meta: { title: '声音测评', theme: 'light' } },
  { path: '/ziqi', name: 'ziqi', component: () => import('../views/ZiqiView.vue'), meta: { title: '子期策划', theme: 'light' } },
  { path: '/create', name: 'create', component: () => import('../views/CreateView.vue'), meta: { title: 'AI 创作工坊', theme: 'light' } },
  { path: '/studio', name: 'studio', component: () => import('../views/StudioView.vue'), meta: { title: '音乐工作站', theme: 'light' } },
  { path: '/works', name: 'works', component: () => import('../views/WorksView.vue'), meta: { title: '音乐库', theme: 'light' } },
  { path: '/my-music', name: 'my-music', component: () => import('../views/MyMusicView.vue'), meta: { title: '我的歌单', theme: 'light' } },
  { path: '/account', name: 'account', component: () => import('../views/AccountView.vue'), meta: { title: '个人中心', theme: 'light' } },

  // ===== 管理后台（独立权限域，/admin 前缀）=====
  { path: '/admin', name: 'admin-overview', component: () => import('../admin/views/OverviewView.vue'), meta: { title: '系统概览', admin: true } },
  { path: '/admin/models', name: 'admin-models', component: () => import('../admin/views/ModelsView.vue'), meta: { title: '模型管理', admin: true } },
  { path: '/admin/workflow', name: 'admin-workflow', component: () => import('../admin/views/WorkflowView.vue'), meta: { title: '智能体工作流', admin: true } },
  { path: '/admin/jobs', name: 'admin-jobs', component: () => import('../admin/views/JobsView.vue'), meta: { title: '任务监控', admin: true } },
  { path: '/admin/knowledge', name: 'admin-knowledge', component: () => import('../admin/views/KnowledgeView.vue'), meta: { title: '声音音乐知识', admin: true } },
  { path: '/admin/users', name: 'admin-users', component: () => import('../admin/views/UsersView.vue'), meta: { title: '用户与配额', admin: true } },
  { path: '/admin/costs', name: 'admin-costs', component: () => import('../admin/views/CostsView.vue'), meta: { title: '计费成本', admin: true } },
  { path: '/admin/quality', name: 'admin-quality', component: () => import('../admin/views/QualityView.vue'), meta: { title: '质量合规', admin: true } },
  { path: '/admin/system', name: 'admin-system', component: () => import('../admin/views/SystemView.vue'), meta: { title: '系统运维', admin: true } },

  { path: '/:pathMatch(.*)*', redirect: '/home' },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  if (!to.meta.public && !getToken()) return { path: '/login', query: { redirect: to.fullPath } }
  if (to.path === '/login' && getToken()) return { path: '/home' }
  document.title = `${to.meta.title || '知弦'} · 知弦 AI 音乐创作平台`
})

export default router
