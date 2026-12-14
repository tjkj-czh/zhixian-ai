<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { http } from '../../api/http'
import { PAGES } from '../../stores/catalog'
import { useAuthStore } from '../../stores/auth'
import AdminBilling from './AdminBilling.vue'
import AdminModels from './AdminModels.vue'
import AdminTable from './AdminTable.vue'

type User = { id: string; username: string; display_name: string | null; role: string; is_active: boolean }
type AdminTask = {
  task_id: string; task_type: string; state: string; stage: string | null
  progress: number | null; elapsed_seconds: number | null; error: string | null
}
type Overview = {
  users: number; projects: number; voices: number
  task_by_state: Record<string, number>
  llm_status: { providers: { name: string; model: string; enabled: boolean; circuit_open: boolean }[] }
}
type Table = { title: string; headers: string[]; rows: (string | number | string[])[][]; empty?: string }
type Agent = { sessions: number; last_activity: string | null; external_model_available: boolean }
type Gpu = { status: string; devices: { index: string; name: string; used_mib: string; total_mib: string; utilization_pct: string }[] }
type Rights = { voice_consents: Record<string, number>; model_licenses: { model_id: string; license_id: string | null }[] }
type Role = { code: string; name: string; menu_count: number; user_count: number }
type System = {
  version: string; environment: string; storage_backend: string; redis_configured: boolean;
  gateway_configured: boolean; creation_queue_per_user: number; voice_concurrency: number
}
type Audit = { id: string; action: string; target: string | null; created_at: string | null }

const route = useRoute()
const auth = useAuthStore()
const page = computed(() => String(route.meta.gatePage || 'admin'))
const pageTitle = computed(() => PAGES[page.value] || '运营管理')
const reload = ref(0)
const filter = ref('')
const taskFilter = ref('')
const loading = ref(false)
const loadError = ref('')
const actionError = ref('')
const actionNotice = ref('')
const updatingUser = ref('')
const overview = ref<Overview>()
const users = ref<User[]>([])
const tasks = ref<AdminTask[]>([])
const tables = ref<Table[]>([])
const taskStates: Record<string, string> = {
  QUEUED: '排队中', RUNNING: '进行中', SUCCEEDED: '已完成', FAILED: '失败', CANCELED: '已取消',
}
const taskTypes: Record<string, string> = {
  compose: '歌曲创作', compose_sync: '同步歌曲创作', revise: '作品修改',
}
const taskStages: Record<string, string> = {
  PREPARING: '准备', GENERATING_LYRICS: '生成歌词', BUILDING_SCORE: '生成曲谱', RENDERING_AUDIO: '渲染音频',
  RENDERING_VOCALS: '合成歌声与伴奏', SAVING_ASSETS: '保存作品', RECOVERED: '恢复排队', COMPLETED: '完成',
}

function showDate(value: string | null) {
  if (!value) return '—'
  return new Date(/(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(value) ? value : value + 'Z').toLocaleString('zh-CN')
}

function yesNo(value: boolean) { return value ? '已配置' : '未配置' }

watch(page, () => {
  filter.value = ''
  taskFilter.value = ''
  actionError.value = ''
  actionNotice.value = ''
  overview.value = undefined
  users.value = []
  tasks.value = []
  tables.value = []
}, { flush: 'sync' })

watch([page, reload, taskFilter], async ([current, , state], _, onCleanup) => {
  const controller = new AbortController()
  const { signal } = controller
  onCleanup(() => controller.abort())
  loadError.value = ''
  loading.value = current !== 'models' && current !== 'billing'
  if (current === 'models' || current === 'billing') return
  try {
    if (current === 'admin') {
      const { data } = await http.get<Overview>('/admin/overview', { signal })
      if (!signal.aborted) overview.value = data
    } else if (current === 'users') {
      const { data } = await http.get<{ users: User[] }>('/admin/users', { signal })
      if (!signal.aborted) users.value = data.users
    } else if (current === 'tasks') {
      tasks.value = []
      const { data } = await http.get<{ tasks: AdminTask[] }>('/admin/tasks', { signal, params: { state: state || undefined } })
      if (!signal.aborted) tasks.value = data.tasks
    } else {
      const result = await loadTables(current, signal)
      if (!signal.aborted) tables.value = result
    }
  } catch (error) {
    if (!signal.aborted) loadError.value = (error as Error).message
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

async function loadTables(current: string, signal: AbortSignal): Promise<Table[]> {
  if (current === 'agents') {
    const { data } = await http.get<Agent>('/admin/agents', { signal })
    return [{ title: '创作智能体', headers: ['智能体', '运行情况'],
      rows: [['子期', [
        data.external_model_available ? '已启用外部模型路由' : '使用本地创作建议',
        data.sessions + ' 个会话',
        '最近活动 ' + showDate(data.last_activity),
      ]]] }]
  }
  if (current === 'gpu') {
    const { data } = await http.get<Gpu>('/admin/gpu', { signal })
    return [{ title: '后端服务可见的 NVIDIA 设备', headers: ['设备', '资源用量'],
      rows: data.devices.map(gpu => [
        gpu.index + ' · ' + gpu.name,
        ['已用显存 ' + (/^\d+$/.test(gpu.used_mib) ? gpu.used_mib + ' MiB' : '不可读取'),
          '总显存 ' + (/^\d+$/.test(gpu.total_mib) ? gpu.total_mib + ' MiB' : '不可读取'),
          'GPU 利用率 ' + (/^\d+$/.test(gpu.utilization_pct) ? gpu.utilization_pct + '%' : '不可读取')],
      ]),
      empty: data.status === 'no_devices' ? '服务主机未发现 NVIDIA GPU' : '服务主机暂无可读取的 NVIDIA 遥测' }]
  }
  if (current === 'rights') {
    const [rights, roles] = await Promise.all([
      http.get<Rights>('/admin/rights', { signal }),
      http.get<{ roles: Role[] }>('/admin/roles', { signal }),
    ])
    const scopes = { analyze: '声音分析', synthesize: '声音合成', train: '模型训练' }
    return [
      { title: '声音使用授权', headers: ['授权用途', '已授权声音画像数'],
        rows: Object.entries(scopes).map(([key, label]) => [label, rights.data.voice_consents[key] ?? 0]) },
      { title: '模型登记许可证', headers: ['模型', '登记许可证'],
        rows: rights.data.model_licenses.map(model => [model.model_id, model.license_id || '未登记']) },
      { title: '平台角色权限', headers: ['角色', '关联菜单及操作、用户'],
        rows: roles.data.roles.map(role => [role.name, [
          role.code === 'super_admin' ? '全部菜单及操作' : role.menu_count + ' 项菜单及操作',
          role.user_count + ' 个用户',
        ]]) },
    ]
  }
  const [system, audit] = await Promise.all([
    http.get<System>('/admin/system', { signal }),
    http.get<{ logs: Audit[] }>('/admin/audit', { signal, params: { limit: 20 } }),
  ])
  const config = system.data
  return [
    { title: '当前部署设置', headers: ['配置项', '当前值'], rows: [
      ['应用版本', config.version], ['运行环境', config.environment], ['存储后端', config.storage_backend],
      ['Redis 配置', yesNo(config.redis_configured)], ['模型网关凭证配置', yesNo(config.gateway_configured)],
      ['每用户创作队列上限', config.creation_queue_per_user], ['声音分析全局并发上限', config.voice_concurrency],
    ] },
    { title: '最近审计记录', headers: ['时间', '操作及对象'],
      rows: audit.data.logs.map(log => [showDate(log.created_at), log.target ? [log.action, log.target] : log.action]) },
  ]
}

const filteredUsers = computed(() => {
  const term = filter.value.trim().toLowerCase()
  return users.value.filter(user => [user.username, user.display_name || ''].some(value => value.toLowerCase().includes(term)))
})

async function toggleUser(user: User) {
  if (updatingUser.value || user.id === auth.user?.id) return
  const enabled = !user.is_active
  if (!window.confirm((enabled ? '启用 ' : '停用 ') + user.username + '？')) return
  updatingUser.value = user.id
  actionError.value = ''
  actionNotice.value = ''
  try {
    const { data } = await http.post<{ is_active: boolean }>('/admin/users/' + user.id + '/toggle', { enabled })
    if (page.value === 'users') {
      const current = users.value.find(item => item.id === user.id)
      if (current) current.is_active = data.is_active
      actionNotice.value = user.username + (data.is_active ? ' 已启用' : ' 已停用')
      reload.value++
    }
  } catch (error) {
    if (page.value === 'users') actionError.value = (error as Error).message
  } finally {
    updatingUser.value = ''
  }
}
</script>

<template>
  <section class="banner">
    <template v-if="page === 'admin'">
      <h1>知弦 · 运营管理中心</h1><p>模型运维 · 任务调度 · 商业运营</p>
    </template>
    <h1 v-else>{{ pageTitle }}</h1>
  </section>

  <AdminModels v-if="page === 'models'" />
  <AdminBilling v-else-if="page === 'billing'" />
  <template v-else>
    <div class="stack" :aria-busy="loading">
      <div class="row">
        <button type="button" :disabled="loading" @click="reload++">刷新状态</button>
        <p v-if="loading" role="status">正在加载</p>
      </div>
      <p v-if="loadError" role="alert">{{ loadError }}</p>
      <template v-if="page === 'admin' && overview">
        <div class="grid4">
          <div class="panel"><small>注册用户</small><div class="stat">{{ overview.users }}</div></div>
          <div class="panel"><small>作品总数</small><div class="stat">{{ overview.projects }}</div></div>
          <div class="panel"><small>声音画像</small><div class="stat">{{ overview.voices }}</div></div>
          <div class="panel"><small>运行任务</small><div class="stat">{{ overview.task_by_state.RUNNING || 0 }}</div></div>
        </div>
        <div class="grid2">
          <AdminTable title="创作任务状态" :headers="['状态', '数量']"
            :rows="Object.entries(overview.task_by_state).map(([state, count]) => [taskStates[state] || state, count])" />
          <section class="panel">
            <div class="row between"><h2>模型运行状态</h2><a href="#models">管理模型</a></div>
            <p v-if="!overview.llm_status.providers.length">暂未接入模型网关</p>
            <p v-for="provider in overview.llm_status.providers" :key="provider.name">
              {{ provider.model }} · {{ !provider.enabled ? '停用' : provider.circuit_open ? '已熔断' : '已接入' }}
            </p>
          </section>
        </div>
      </template>
      <section v-else-if="page === 'users'" class="panel">
        <div class="field">
          <label for="adminFilter">筛选用户</label>
          <input id="adminFilter" v-model="filter" placeholder="输入账号或昵称">
        </div>
        <p v-if="actionError" role="alert">{{ actionError }}</p>
        <p v-if="actionNotice" role="status">{{ actionNotice }}</p>
        <p v-if="!loading && !loadError && !filteredUsers.length">未找到符合条件的用户</p>
        <table v-if="filteredUsers.length" class="song-table">
          <thead><tr><th>账号</th><th>角色、状态及操作</th></tr></thead>
          <tbody>
            <tr v-for="user in filteredUsers" :key="user.id">
              <td>
                {{ user.username }}
                <div v-if="user.display_name && user.display_name !== user.username"><small>{{ user.display_name }}</small></div>
              </td>
              <td>
                <div>{{ user.role === 'admin' ? '管理员' : '用户' }} · <span>{{ user.is_active ? '正常' : '已停用' }}</span></div>
                <span v-if="user.id === auth.user?.id">当前账号</span>
                <button v-else type="button" class="ghost" :disabled="!!updatingUser" @click="toggleUser(user)">
                  {{ user.is_active ? '停用' : '启用' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
      <section v-else-if="page === 'tasks'" class="panel">
        <div class="field">
          <label for="adminTaskFilter">按状态筛选任务</label>
          <select id="adminTaskFilter" v-model="taskFilter">
            <option value="">全部状态</option>
            <option v-for="(label, state) in taskStates" :key="state" :value="state">{{ label }}</option>
          </select>
        </div>
        <p v-if="!loading && !loadError && !tasks.length">暂无符合条件的任务</p>
        <table v-if="tasks.length" class="song-table">
          <thead><tr><th>任务</th><th>执行情况</th></tr></thead>
          <tbody><tr v-for="task in tasks" :key="task.task_id">
            <td>
              <div>{{ taskTypes[task.task_type] || task.task_type }}</div>
              <div><small>{{ task.task_id.slice(0, 16) }}<wbr>{{ task.task_id.slice(16) }}</small></div>
            </td>
            <td>
              <div>{{ taskStates[task.state] || task.state }}</div>
              <div v-if="task.stage">{{ taskStages[task.stage] || task.stage }}</div>
              <div v-if="task.progress != null">进度 {{ task.progress }}%</div>
              <div v-if="task.elapsed_seconds != null">耗时 {{ task.elapsed_seconds }} 秒</div>
              <div v-if="task.error">{{ task.error }}</div>
            </td>
          </tr></tbody>
        </table>
      </section>
      <AdminTable v-for="table in tables" :key="table.title" v-bind="table" />
    </div>
  </template>
</template>
