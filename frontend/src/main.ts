import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { bootEngine } from './engine/prototype'
import { useAuthStore } from './stores/auth'

/**
 * 正式前端入口。
 * Vue 挂载到页面真实根节点 #vue-root，App.vue 经 RouterView 渲染正式
 * Layout；视图与交互仍由 V3.3 派生引擎写入 Layout 提供的 #app 容器，
 * 与 public/app.js 同一份代码、逐字一致，视觉零改动。
 * Vue 层负责路由导航、元信息、会话状态与真实 API。
 */
const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
app.use(router)
const mountRoot = document.getElementById('vue-root')
if (!mountRoot) throw new Error('缺少 Vue 挂载根节点 #vue-root')
app.mount(mountRoot)

/**
 * 引擎 render() 依赖 #app 容器存在。Vue 的 RouterView 首次渲染在微任务中完成，
 * 必须等 #app 真正进入文档后再启动引擎，否则首次进入首页会报
 * "Cannot set property 'innerHTML' of null" 并白屏。
 */
function startEngineWhenHostReady(attempt = 0) {
  if (document.getElementById('app')) {
    bootEngine()
    return
  }
  if (attempt >= 60) {
    console.error('[zhixian] #app 容器迟迟未渲染，引擎未启动')
    return
  }
  // 用宏任务轮询：微任务 nextTick 可能在 Vue 首次 DOM 插入前连续跑完
  setTimeout(() => startEngineWhenHostReady(attempt + 1), 16)
}
setTimeout(() => startEngineWhenHostReady(), 0)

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
