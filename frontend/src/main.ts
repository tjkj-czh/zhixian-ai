import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { bootEngine } from './engine/prototype'
import { useAuthStore } from './stores/auth'
import { zxFontBoot } from './stores/ui'

/**
 * 正式前端入口（P0-01 迁移中）。
 *
 * 已迁移页面（home/explore/landing/home-compact/discover/search/profile/
 * library/favorites/albums/history/playlist/player/player-night）由
 * RouterView 渲染真实 Vue 组件，引擎不再参与。
 * 其余页面（声音实验室、创作链、管理后台）过渡期仍由引擎渲染，
 * 全部迁完后移除 bootEngine 与引擎文件（归档）。
 */
const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
app.use(router)
const mountRoot = document.getElementById('vue-root')
if (!mountRoot) throw new Error('缺少 Vue 挂载根节点 #vue-root')
app.mount(mountRoot)

// 声音实验室等待迁入期间，引擎仍负责其余页面的渲染与交互。
// 必须等 Router 初始导航完成（视图真实挂载）后再启动引擎，否则引擎首渲染
// 找不到 #app 容器会崩溃。
router.isReady().then(() => {
  setTimeout(() => bootEngine(), 0)
}).catch(() => {})

// 字体偏好（非敏感用户偏好，允许持久化）
zxFontBoot()

// 会话恢复：Vue 层用真实后端恢复认证状态（与引擎共用同一会话存储，过渡期）
const auth = useAuthStore(pinia)
auth.bootstrap().catch(() => {})
