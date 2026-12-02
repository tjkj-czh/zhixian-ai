<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'

const users = ref<any[]>([])
const quotas = ref<any[]>([])
const error = ref('')
async function load() {
  try {
    users.value = (await api.adminUsers()).users || []
    quotas.value = (await api.adminQuotas()).quotas || []
  } catch (e: any) { error.value = e.message }
}
onMounted(load)
async function toggle(id: string) {
  try { await api.adminToggleUser(id); await load() } catch (e: any) { error.value = e.message }
}
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">用户与配额</h2>
    <div v-if="error" class="zx-alert error">{{ error }}</div>
    <div class="zx-card">
      <h3 class="zx-card-title">用户列表</h3>
      <table class="t">
        <thead><tr><th>用户名</th><th>显示名</th><th>角色</th><th>状态</th><th>注册时间</th><th></th></tr></thead>
        <tbody>
          <tr v-for="u in users" :key="u.id">
            <td><b>{{ u.username }}</b></td><td>{{ u.display_name }}</td>
            <td><span class="zx-tag" :class="u.role==='admin'?'gold':''">{{ u.role }}</span></td>
            <td>{{ u.is_active ? '正常' : '已停用' }}</td>
            <td>{{ new Date(u.created_at).toLocaleDateString() }}</td>
            <td><button class="zx-btn btn-sm" @click="toggle(u.id)">{{ u.is_active?'停用':'启用' }}</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="zx-card">
      <h3 class="zx-card-title">额度账本</h3>
      <table class="t">
        <thead><tr><th>用户</th><th>类型</th><th>余额</th><th>已用</th></tr></thead>
        <tbody>
          <tr v-for="q in quotas" :key="q.id">
            <td class="mono">{{ q.user_id.slice(0,12) }}</td><td>{{ q.quota_type }}</td>
            <td>{{ q.balance }}</td><td>{{ q.used }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1100px; margin: 0 auto; }
.t { width: 100%; border-collapse: collapse; font-size: 13px; }
.t th { text-align: left; color: var(--zx-ink-3); padding: 10px; border-bottom: 1px solid var(--zx-line); font-weight: 500; }
.t td { padding: 12px 10px; border-bottom: 1px solid var(--zx-line); }
.mono { font-family: monospace; color: var(--zx-ink-3); }
</style>
