<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'

const tasks = ref<any[]>([])
const state = ref('')
const error = ref('')
async function load() {
  try { tasks.value = (await api.adminTasks(state.value ? { state: state.value } : {})).tasks || [] }
  catch (e: any) { error.value = e.message }
}
onMounted(load)
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">任务监控</h2>
    <div v-if="error" class="zx-alert error">{{ error }}</div>
    <div class="zx-card">
      <div class="zx-flex zx-gap-8" style="margin-bottom:16px">
        <select v-model="state" class="zx-select" style="width:180px" @change="load">
          <option value="">全部状态</option>
          <option v-for="s in ['QUEUED','RUNNING','SUCCEEDED','FAILED','CANCELED']" :key="s" :value="s">{{ s }}</option>
        </select>
        <button class="zx-btn btn-sm" @click="load">刷新</button>
      </div>
      <table class="job-table" v-if="tasks.length">
        <thead><tr><th>任务ID</th><th>类型</th><th>状态</th><th>进度</th><th>创建时间</th></tr></thead>
        <tbody>
          <tr v-for="t in tasks" :key="t.id">
            <td class="mono">{{ t.id.slice(0,12) }}</td>
            <td>{{ t.task_type }}</td>
            <td><span class="zx-tag" :class="t.state==='SUCCEEDED'?'':'gold'">{{ t.state }}</span></td>
            <td>{{ t.progress != null ? Math.round(t.progress*100)+'%' : '—' }}</td>
            <td>{{ new Date(t.created_at).toLocaleString() }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="zx-empty" style="padding:30px">暂无任务记录</div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1100px; margin: 0 auto; }
.job-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.job-table th { text-align: left; color: var(--zx-ink-3); padding: 10px; border-bottom: 1px solid var(--zx-line); font-weight: 500; }
.job-table td { padding: 12px 10px; border-bottom: 1px solid var(--zx-line); }
.mono { font-family: monospace; color: var(--zx-ink-3); }
</style>
