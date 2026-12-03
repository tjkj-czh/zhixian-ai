<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { PAGES } from '../stores/catalog'

/**
 * 未登录/权限门禁页（引擎 render() 门禁分支的 Vue 原位移植，DOM 与类名逐字一致）。
 */
const route = useRoute()
const auth = useAuthStore()
const page = computed(() => String(route.meta.gatePage || route.name || ''))
const needAdmin = computed(() => route.meta.gateLevel === 'admin')

const gt = computed(() => (needAdmin.value ? '需要管理员权限' : '请先登录'))
const gd = computed(() =>
  needAdmin.value
    ? (auth.isLoggedIn ? '当前账号不是管理员，无法访问运营后台。' : '运营后台需要管理员账号登录。')
    : `「${PAGES[page.value] || '该页面'}」需要登录后才能使用。`)
const prompted = ref('')

// 登录成功后回到目标页面（P0-03，与引擎 render() 同效）
watch(() => auth.isLoggedIn, (ok) => {
  if (ok) go(String(route.meta.gatePage || 'home'))
})

function go(p: string) { location.hash = p }

onMounted(() => {
  document.title = gt.value + ' · 知弦'
  document.body.classList.remove('zx-reference')
  // 门禁页也由 Vue 渲染，引擎据此退出（过渡期）
  document.body.dataset.zxVuePage = page.value
  // 与原型一致：每个页面只自动弹出一次登录框（仅在引导完成且确实未登录时）
  if (!auth.isLoggedIn && auth.ready && prompted.value !== page.value) {
    prompted.value = page.value
    auth.openAuthDialog('login')
  }
})
onBeforeUnmount(() => { delete document.body.dataset.zxVuePage })
</script>

<template>
  <div id="app" class="zx-engine-host">
    <div class="z-app" style="display:block;min-height:100vh;height:auto;overflow:auto;padding:0 16px;box-sizing:border-box">
      <section class="panel" style="max-width:560px;margin:12vh auto;text-align:center;padding:clamp(24px,4vh,44px)">
        <h2>{{ gt }}</h2>
        <p>{{ gd }}</p>
        <div class="row" style="justify-content:center;margin-top:1.2em;gap:.8em">
          <template v-if="needAdmin">
            <button v-if="auth.isLoggedIn" class="primary" @click="go('home')"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10 12 3l9 7v10h-6v-6H9v6H3Z"/></svg>返回首页</button>
            <button v-else class="primary" @click="auth.openAuthDialog('login')"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21v-2a8 8 0 0 1 16 0v2"/></svg>登录</button>
          </template>
          <template v-else>
            <button class="primary" @click="auth.openAuthDialog('login')"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21v-2a8 8 0 0 1 16 0v2"/></svg>立即登录</button>
            <button class="z-outline" @click="go('home')"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10 12 3l9 7v10h-6v-6H9v6H3Z"/></svg>返回首页</button>
          </template>
        </div>
        <p style="margin:1em 0 0"><small>登录后即可继续使用；也可以先返回首页浏览公开内容。</small></p>
      </section>
    </div>
  </div>
</template>
