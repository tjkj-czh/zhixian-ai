<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useStore } from '../../stores'

const router = useRouter()
const route = useRoute()
const store = useStore()

const modules = [
  { path: '/admin', label: '系统概览', icon: '◈', exact: true },
  { path: '/admin/models', label: '模型管理', icon: '◉' },
  { path: '/admin/workflow', label: '智能体工作流', icon: '✦' },
  { path: '/admin/jobs', label: '任务监控', icon: '▤' },
  { path: '/admin/knowledge', label: '声音音乐知识', icon: '▣' },
  { path: '/admin/users', label: '用户与配额', icon: '☺' },
  { path: '/admin/costs', label: '计费成本', icon: '¥' },
  { path: '/admin/quality', label: '质量合规', icon: '✓' },
  { path: '/admin/system', label: '系统运维', icon: '⚙' },
]

function isActive(path: string, exact?: boolean) {
  return exact ? route.path === path : route.path.startsWith(path)
}

onMounted(async () => {
  if (!store.user) await store.fetchMe()
})
</script>

<template>
  <div class="zx-page admin">
    <div class="zx-main">
      <aside class="admin-sidebar">
        <div class="admin-brand" @click="router.push('/home')">
          <img src="/zhixian-logo.png" alt="知弦" />
          <span>管理后台</span>
        </div>
        <nav>
          <div class="nav-section">运营中心</div>
          <a v-for="m in modules.slice(0, 5)" :key="m.path"
             :class="{ active: isActive(m.path, m.exact) }" @click="router.push(m.path)">
            <span class="ico">{{ m.icon }}</span>{{ m.label }}
          </a>
          <div class="nav-section">商业与治理</div>
          <a v-for="m in modules.slice(5)" :key="m.path"
             :class="{ active: isActive(m.path) }" @click="router.push(m.path)">
            <span class="ico">{{ m.icon }}</span>{{ m.label }}
          </a>
        </nav>
        <div class="back-user" @click="router.push('/home')">← 返回用户端</div>
      </aside>
      <div style="flex:1;min-width:0;display:flex;flex-direction:column">
        <header class="admin-topbar">
          <span class="crumb">管理后台 / {{ (route.meta.title) }}</span>
          <div class="right">
            <span class="badge">Admin</span>
            <span class="avatar">{{ (store.user?.display_name || '管')[0] }}</span>
          </div>
        </header>
        <main class="zx-content">
          <router-view />
        </main>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin { background: #F5F9FA; }
.admin-sidebar {
  width: 220px; flex-shrink: 0; background: linear-gradient(180deg, #0F3444, #0B2836);
  color: #CFE2E6; display: flex; flex-direction: column;
}
.admin-brand { padding: 20px 18px; border-bottom: 1px solid rgba(255,255,255,.1); cursor: pointer; }
.admin-brand img { width: 130px; filter: brightness(0) invert(1); display: block; }
.admin-brand span { font-size: 12px; color: var(--zx-gold); letter-spacing: 2px; }
.admin-sidebar nav { flex: 1; padding: 12px 10px; overflow-y: auto; }
.nav-section { font-size: 11px; color: #6E9AA4; padding: 12px 12px 6px; letter-spacing: 1px; }
.admin-sidebar nav a {
  display: flex; align-items: center; gap: 10px; padding: 9px 12px; margin: 2px 0;
  border-radius: 8px; color: #BFD8DC; font-size: 14px; cursor: pointer; transition: .18s;
}
.admin-sidebar nav a:hover { background: rgba(255,255,255,.07); color: #fff; }
.admin-sidebar nav a.active { background: rgba(201,161,91,.2); color: #F0D9A8; border-left: 3px solid var(--zx-gold); }
.admin-sidebar nav a .ico { width: 18px; text-align: center; }
.back-user { padding: 16px; font-size: 13px; color: #8FB4BC; cursor: pointer; border-top: 1px solid rgba(255,255,255,.1); }
.back-user:hover { color: #fff; }
.admin-topbar {
  height: 60px; flex-shrink: 0; display: flex; align-items: center; justify-content: space-between;
  padding: 0 28px; background: #fff; border-bottom: 1px solid var(--zx-line);
}
.crumb { font-size: 14px; color: var(--zx-ink-2); }
.right { display: flex; align-items: center; gap: 14px; }
.badge { font-size: 12px; padding: 4px 10px; border-radius: 12px; background: var(--zx-gold-pale); color: #8A6B2F; }
.avatar { width: 32px; height: 32px; border-radius: 50%; background: var(--zx-indigo); color: #fff; display: grid; place-items: center; font-size: 14px; }
@media (max-width: 760px) { .admin-sidebar { width: 60px; } .admin-brand img, .admin-sidebar nav a, .nav-section, .back-user { font-size: 0; } .admin-sidebar nav a .ico { font-size: 18px; } }
</style>
