<script setup lang="ts">
import { computed, watch, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import ZIcon from '../components/ZIcon.vue'
import GateView from '../views/GateView.vue'
import { useAuthStore } from '../stores/auth'
import { PAGES, searchText } from '../stores/catalog'
import { toast, dialog, zIcon } from '../stores/ui'

/**
 * 运营后台布局（引擎 header() + sidebar(true) 旧皮肤的原位移植，DOM 与类名逐字一致）。
 * 最终 DOM：#app > header.header + div.shell.admin-shell > aside.sidebar + main.workspace。
 */
const route = useRoute()
const auth = useAuthStore()
/* 页面标识：admin 路由以嵌套子路由（name='<page>-view'）挂载，route.name 拿到的是
 * 子路由名；引擎侧的页面名记录在路由 meta.gatePage（父级 meta 会被子路由合并继承），
 * 与 AdminView 共用同一判定，避免落到 names 兜底分支。 */
const page = computed(() => String(route.meta.gatePage || route.name || 'admin'))

const NAV: Array<[string, string]> = [
  ['home', '首页'], ['create', 'AI 创作'], ['voice', '声音测评'],
  ['discover', '作品广场'], ['studio', '创作工具'], ['member', '会员方案'],
]
const ADMIN_NAV: Array<[string, string]> = [
  ['admin', 'chart'], ['users', 'user'], ['models', 'cpu'], ['agents', 'spark'],
  ['tasks', 'list'], ['gpu', 'cpu'], ['rights', 'lock'], ['billing', 'chart'], ['sys', 'settings'],
]

const userTitle = computed(() => (auth.user ? auth.user.display_name || auth.user.username : ''))

/** 管理员权限边界（P0-03/P0-07）：URL 不变，未授权时渲染门禁页 */
const allowed = computed(() => auth.isLoggedIn && auth.isAdmin)

// 依赖 allowed：管理员登录翻转后需重新应用 title / body 标记（GateView 卸载时会清理）
watch(() => [page.value, allowed.value, auth.ready] as const, ([p, layoutAllowed, ready]) => {
  if (ready && !layoutAllowed) return
  // 引擎管理分支：body 不带 zx-reference，标题取 names[page]
  document.title = (PAGES[p] || '知弦') + ' · 知弦'
  document.body.classList.remove('zx-reference')
  document.body.dataset.zxVuePage = String(p)
}, { immediate: true, flush: 'post' })
onBeforeUnmount(() => { delete document.body.dataset.zxVuePage })

function onLoginClick() {
  if (auth.isLoggedIn) { toast('已登录：' + (auth.user!.display_name || auth.user!.username)); return }
  auth.openAuthDialog('login')
}
function onProfileGo() {
  const dlg = document.getElementById('dialog') as HTMLDialogElement | null
  if (dlg && dlg.open) dlg.close()
  location.hash = 'profile'
}
function onSearchDialog() {
  dialog('搜索音乐', '<form class="field"><label for="searchInput">歌名或风格</label>' +
    '<input id="searchInput" name="keyword" required>' + `<button class="primary">${zIcon('search')}搜索</button></form>`)
  const popup = document.getElementById('dialog') as HTMLDialogElement | null
  popup?.querySelector('form')?.addEventListener('submit', (event) => {
    event.preventDefault()
    const keyword = String(new FormData(event.currentTarget as HTMLFormElement).get('keyword') || '').trim()
    if (!keyword) return
    searchText.value = keyword
    popup.close()
    location.hash = 'search'
  })
}
function onNotifications() {
  dialog('消息通知', '<p>暂无运营通知。</p>')
}
</script>

<template>
  <!-- 认证引导中：空白占位（bootstrap 完成后按权限渲染门禁或后台） -->
  <div v-if="!auth.ready" id="app" class="zx-engine-host"></div>
  <GateView v-else-if="!allowed" />
  <template v-else>
    <div id="app" class="zx-engine-host">
      <header class="header">
        <a class="brand" href="#home"><img src="/assets/logo-ink.png?v=20261210" alt="知弦 ZHIXIAN"></a>
        <nav>
          <a v-for="[p, t] in NAV" :key="p" :href="'#' + p" :class="{ active: page === p }">{{ t }}</a>
        </nav>
        <div class="actions">
          <button class="ghost" data-action="search-dialog" aria-label="搜索音乐" @click="onSearchDialog"><ZIcon n="search" /></button>
          <button class="ghost" data-action="notifications" aria-label="消息通知" @click="onNotifications"><ZIcon n="bell" /></button>
          <template v-if="auth.isLoggedIn">
            <button class="pill" data-action="profile-go" @click="onProfileGo"><ZIcon n="user" />{{ userTitle }}</button>
            <button class="ghost" data-action="logout" @click="auth.logout()"><ZIcon n="user" />退出</button>
          </template>
          <button v-else class="pill" data-action="login" @click="onLoginClick"><ZIcon n="user" />登录 / 注册</button>
        </div>
      </header>
      <div class="shell admin-shell">
        <aside class="sidebar">
          <a href="#home"><ZIcon n="home" />返回客户端</a>
          <div class="group">运营管理</div>
          <a v-for="[p, i] in ADMIN_NAV" :key="p" :href="'#' + p" :class="{ active: page === p }"><ZIcon :n="i" />{{ PAGES[p] }}</a>
        </aside>
        <main class="workspace">
          <RouterView />
        </main>
      </div>
    </div>
  </template>
</template>
