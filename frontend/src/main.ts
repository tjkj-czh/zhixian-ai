import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { bootEngine } from './engine/prototype'
import { useAuthStore } from './stores/auth'

/**
 * 正式前端入口。
 * 视图与交互由 V3.3 派生引擎接管（与 public/app.js 同一份代码，逐字一致）；
 * Vue 层负责路由元信息、权限守卫、状态与真实 API。
 * Vue 挂载到脱离文档的元素：body 结构保持与原型完全一致，不产生任何额外 DOM。
 */
const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
app.use(router)
app.mount(document.createElement('div'))

bootEngine()

type Engine = {
  getState?: () => { zxUser: unknown }
  setUser?: (u: unknown) => void
  render?: () => void
}
const engine = () => (window as unknown as { __ZX_ENGINE__?: Engine }).__ZX_ENGINE__

/** hash 路由保持 #home 原样，Vue Router 用内存历史同步，仅用于 meta 与权限判定 */
function syncRoute() {
  const raw = (location.hash.slice(1) || document.body.dataset.defaultPage || 'home').replace(/^\//, '')
  router.replace('/' + (raw || 'home')).catch(() => {})
}
window.addEventListener('hashchange', syncRoute)
syncRoute()

// Vue 层用 Axios 恢复真实会话，仅在状态不一致时同步给引擎，避免多余重绘
const auth = useAuthStore(pinia)
auth
  .bootstrap()
  .then(() => {
    const current = engine()?.getState?.().zxUser ?? null
    const next = auth.user ?? null
    if (JSON.stringify(current) !== JSON.stringify(next)) engine()?.setUser?.(next)
  })
  .catch(() => {})
