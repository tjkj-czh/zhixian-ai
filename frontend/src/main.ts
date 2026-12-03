import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import { zxFontBoot } from './stores/ui'

/**
 * 正式前端入口（P0-01 完成）。
 *
 * 全部 37 条路由由 RouterView 渲染真实 Vue 组件；原型业务引擎
 * （prototype.js / app.js）已归档至 legacy/，不再参与正式运行链路。
 * 视觉保持 1:1：样式文件与视觉资源仍由 index.html 原样引用，零改动。
 */
const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
app.use(router)
const mountRoot = document.getElementById('vue-root')
if (!mountRoot) throw new Error('缺少 Vue 挂载根节点 #vue-root')
app.mount(mountRoot)

void router.isReady()

// 字体偏好（非敏感用户偏好，允许持久化）
zxFontBoot()

// 会话恢复：通过真实后端恢复认证状态（P0-04 单一认证真源）
const auth = useAuthStore(pinia)
auth.bootstrap().catch(() => {})
