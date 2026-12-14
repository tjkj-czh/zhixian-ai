<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { http } from '../../api/http'
import ZIcon from '../../components/ZIcon.vue'
import AdminProviders from './AdminProviders.vue'

type Model = {
  id: string
  model_id: string
  provider: string
  capabilities: string[]
  health: string
  enabled: boolean
  priority: number
  license_id: string | null
}
type ModelList = {
  models: Model[]
  gateway_configured: boolean
  llm_status: {
    breaker_open: boolean
    breaker_failures: number
    providers: { model: string; capabilities: string[]; enabled: boolean; priority: number; circuit_open: boolean; managed_id: string | null }[]
  }
}

const data = ref<ModelList>()
const loadError = ref('')
const loading = ref(true)
const notice = ref('')
const operationError = ref('')
const formError = ref('')
const reload = ref(0)
const pending = ref(false)
const dialog = ref<HTMLDialogElement>()
const editing = ref('')
const form = ref(newForm())
const stateNames: Record<string, string> = {
  unknown: '未探测', healthy: '连接正常', unavailable: '当前无法连接网关',
  unhealthy: '连接失败', circuit_open: '已熔断',
}

function newForm() {
  return { modelId: '', provider: 'gateway', json: true, priority: 100, license: '', enabled: false }
}

watch(reload, (_, __, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  loadError.value = ''
  void http.get<ModelList>('/admin/models', { signal: controller.signal }).then(({ data: result }) => {
    if (!controller.signal.aborted) data.value = result
  }).catch((error: Error) => {
    if (!controller.signal.aborted) loadError.value = error.message
  }).finally(() => {
    if (!controller.signal.aborted) loading.value = false
  })
}, { immediate: true })

const runtimeOnly = computed(() => data.value?.llm_status.providers.filter(
  provider => !provider.managed_id && !data.value?.models.some(model => model.model_id === provider.model),
) ?? [])

function modelHealth(model: Model) {
  const provider = data.value?.llm_status.providers.find(item => !item.managed_id && item.model === model.model_id)
  if (provider && model.provider !== 'gateway') return '使用部署默认配置'
  if (provider?.circuit_open) return '已熔断'
  if (!provider) return model.provider === 'gateway' ? '未接入网关' : '仅登记'
  return stateNames[model.health] || model.health
}

async function openEditor(model?: Model, deployed = '') {
  editing.value = model?.id ?? ''
  formError.value = ''
  form.value = newForm()
  if (model) {
    form.value = {
      modelId: model.model_id, provider: model.provider === 'gateway' ? 'gateway' : 'custom',
      json: model.capabilities.includes('json'), priority: model.priority,
      license: model.license_id || '', enabled: model.enabled,
    }
  } else if (deployed) {
    const runtime = runtimeOnly.value.find(provider => provider.model === deployed)
    if (runtime) {
      form.value = { ...form.value, modelId: deployed, enabled: runtime.enabled,
        json: runtime.capabilities.includes('json'), priority: runtime.priority }
    }
  }
  await nextTick()
  dialog.value?.showModal()
}

async function save() {
  if (pending.value) return
  const draft = form.value
  const modelId = draft.modelId.trim()
  if (!editing.value && !/^[A-Za-z0-9][A-Za-z0-9._:/-]*$/.test(modelId)) {
    formError.value = '请输入供应商提供的模型 ID，可包含字母、数字、点、下划线、冒号、斜杠和连字符。'
    return
  }
  pending.value = true
  formError.value = ''
  operationError.value = ''
  notice.value = ''
  const settings = { provider: draft.provider, enabled: draft.enabled, priority: draft.priority,
    capabilities: draft.json ? ['chat', 'json'] : ['chat'], license_id: draft.license.trim() || null }
  try {
    if (editing.value) await http.put('/admin/models/records/' + editing.value, settings)
    else await http.post('/admin/models', { ...settings, model_id: modelId })
    dialog.value?.close()
    notice.value = editing.value ? '模型配置已保存' : '模型已登记'
    reload.value++
  } catch (error) {
    formError.value = (error as Error).message
  } finally {
    pending.value = false
  }
}

async function probe(modelId: string) {
  if (pending.value) return
  pending.value = true
  notice.value = ''
  operationError.value = ''
  try {
    const { data: result } = await http.post<{ health: string }>('/admin/models/probe', { model_id: modelId })
    notice.value = modelId + ' · ' + (stateNames[result.health] || result.health)
    reload.value++
  } catch (error) {
    operationError.value = (error as Error).message
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="stack">
  <AdminProviders />
  <details class="panel" :aria-busy="loading">
    <summary>部署网关与历史模型登记</summary>
    <div class="row between">
      <button type="button" :disabled="loading" @click="reload++">刷新状态</button>
      <button type="button" :disabled="pending" @click="openEditor()"><ZIcon n="plus" />登记模型</button>
    </div>
    <p v-if="loadError" role="alert">{{ loadError }}</p>
    <p v-if="operationError" role="alert">{{ operationError }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="loading && !data" role="status">正在加载模型</p>
    <template v-if="data">
      <p v-if="!data.gateway_configured" class="notice">部署环境尚未配置模型网关凭证。可先登记模型，配置凭证后可探测和调用。</p>
      <p>模型熔断{{ data.llm_status.breaker_open ? '已开启' : '未开启' }} · 连续失败 {{ data.llm_status.breaker_failures }}</p>
      <p v-if="!data.models.length && !runtimeOnly.length">尚未配置模型</p>
      <table v-else class="song-table">
        <thead><tr><th>模型 ID</th><th>连接方式</th><th>状态</th><th>优先级</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="model in data.models" :key="model.id">
            <td>{{ model.model_id }}</td>
            <td>{{ model.provider === 'gateway' ? '部署网关' : '模型登记' }}</td>
            <td>{{ model.enabled ? '启用' : '停用' }} · {{ modelHealth(model) }}</td>
            <td>{{ model.priority }}</td>
            <td>
              <button type="button" class="ghost" :disabled="pending" @click="openEditor(model)">编辑</button>
              <button v-if="model.provider === 'gateway' || data.llm_status.providers.some(p => !p.managed_id && p.model === model.model_id)"
                type="button" class="ghost" :disabled="pending" @click="probe(model.model_id)">探测连接</button>
            </td>
          </tr>
          <tr v-for="provider in runtimeOnly" :key="provider.model">
            <td>{{ provider.model }}</td><td>部署默认</td>
            <td>{{ provider.circuit_open ? '已熔断' : '已接入网关' }}</td><td>{{ provider.priority }}</td>
            <td>
              <button type="button" class="ghost" :disabled="pending" @click="openEditor(undefined, provider.model)">登记</button>
              <button type="button" class="ghost" :disabled="pending" @click="probe(provider.model)">探测连接</button>
            </td>
          </tr>
        </tbody>
      </table>
    </template>
  </details>
  </div>

  <dialog ref="dialog" class="dialog" aria-labelledby="model-editor-heading" @cancel.prevent="!pending && dialog?.close()">
    <div class="row between">
      <h2 id="model-editor-heading">{{ editing ? '编辑模型' : '新增模型' }}</h2>
      <button type="button" class="ghost" :disabled="pending" @click="dialog?.close()">关闭</button>
    </div>
    <form class="zx-dialog-body" @submit.prevent="save">
      <div class="field">
        <label for="admin-model-id">模型 ID</label>
        <input id="admin-model-id" v-model="form.modelId" :readonly="!!editing" required maxlength="80" autocomplete="off">
      </div>
      <div class="field">
        <label for="admin-model-provider">连接方式</label>
        <select id="admin-model-provider" v-model="form.provider">
          <option value="gateway">使用部署网关</option><option value="custom">仅登记模型资料</option>
        </select>
      </div>
      <div class="field">
        <label for="admin-model-priority">优先级（数字越小越优先）</label>
        <input id="admin-model-priority" v-model.number="form.priority" type="number" required min="0" max="1000">
      </div>
      <div class="field">
        <label for="admin-model-license">许可证标识</label>
        <input id="admin-model-license" v-model="form.license" maxlength="40" autocomplete="off">
      </div>
      <div class="row">
        <label><input v-model="form.json" type="checkbox"> 支持 JSON 输出</label>
        <label><input v-model="form.enabled" type="checkbox"> 启用模型</label>
      </div>
      <p v-if="formError" role="alert">{{ formError }}</p>
      <button type="submit" class="primary" :disabled="pending">{{ pending ? '正在保存' : '保存模型' }}</button>
    </form>
  </dialog>
</template>
