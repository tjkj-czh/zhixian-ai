<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { http } from '../../api/http'
import ZIcon from '../../components/ZIcon.vue'

type Supplier = {
  id: string
  name: string
  base_url: string
  model: string
  capability: 'chat' | 'image'
  json_output: boolean
  enabled: boolean
  preferred: boolean
}

const presets = [
  { id: 'deepseek', name: 'DeepSeek', url: 'https://api.deepseek.com/v1', model: 'deepseek-chat', json: true },
  { id: 'openai', name: 'OpenAI', url: 'https://api.openai.com/v1', model: 'gpt-4o-mini', json: true },
  { id: 'siliconflow', name: '硅基流动', url: 'https://api.siliconflow.cn/v1', model: '', json: false },
  { id: 'modelscope', name: '魔搭 ModelScope', url: 'https://api-inference.modelscope.cn/v1', model: '', json: false },
]

const editor = ref<HTMLDialogElement>()
const form = ref(emptyForm())
const suppliers = ref<Supplier[]>([])
const choices = ref<string[]>([])
const loading = ref(true)
const busy = ref('')
const editError = ref('')
const editStatus = ref('')
const error = ref('')
const status = ref('')
let listRequest: AbortController | undefined

function emptyForm() {
  return { id: '', preset: '', name: '', baseUrl: '', apiKey: '', model: '',
    capability: 'chat' as Supplier['capability'], jsonOutput: true }
}

function clearTest() {
  editError.value = ''
  editStatus.value = ''
}

function changeConnection() {
  clearTest()
  choices.value = []
}

function applyPreset() {
  const preset = presets.find(item => item.id === form.value.preset)
  changeConnection()
  if (!preset) return
  Object.assign(form.value, { name: preset.name, baseUrl: preset.url, apiKey: '',
    model: preset.model, capability: 'chat', jsonOutput: preset.json })
}

function changeModel() {
  if (/^(gpt-image|dall-e)(-|$)/i.test(form.value.model.trim())) form.value.capability = 'image'
  clearTest()
}

async function load() {
  listRequest?.abort()
  const controller = new AbortController()
  listRequest = controller
  loading.value = true
  error.value = ''
  try {
    const { data } = await http.get<{ providers: Supplier[] }>('/admin/providers', { signal: controller.signal })
    if (!controller.signal.aborted) suppliers.value = data.providers
  } catch (reason) {
    if (!controller.signal.aborted) error.value = (reason as Error).message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => listRequest?.abort())

function open(supplier?: Supplier) {
  form.value = emptyForm()
  if (supplier) {
    const { id, name, base_url, model, capability, json_output } = supplier
    Object.assign(form.value, { id, name, baseUrl: base_url, model, capability, jsonOutput: json_output })
  }
  changeConnection()
  editor.value?.showModal()
}

function connection() {
  return { id: form.value.id || undefined, base_url: form.value.baseUrl.trim(),
    api_key: form.value.apiKey.trim() || undefined }
}

async function submit(action: 'discover' | 'test' | 'save') {
  if (busy.value) return
  clearTest()
  const target = connection()
  if (!target.base_url || (!target.id && !target.api_key)) {
    editError.value = '请填写接口地址和 API Key。'
    return
  }
  if (action !== 'discover' && (!form.value.name.trim() || !form.value.model.trim())) {
    editError.value = '请填写供应商名称，再选择或输入模型 ID。'
    return
  }
  const settings = { ...target, name: form.value.name.trim(), model: form.value.model.trim(),
    capability: form.value.capability, json_output: form.value.capability === 'chat' && form.value.jsonOutput }
  busy.value = action
  try {
    if (action === 'discover') {
      const { data } = await http.post<{ models: string[] }>('/admin/providers/discover', target)
      choices.value = data.models
      if (!form.value.model && choices.value.length === 1) {
        form.value.model = choices.value[0]
        changeModel()
      }
      editStatus.value = choices.value.length
        ? '已读取 ' + choices.value.length + ' 个模型，请从列表选择。'
        : '供应商未返回模型，可以手动输入模型 ID。'
    } else if (action === 'test') {
      const image = settings.capability === 'image'
      await http.post('/admin/providers/test', settings, image ? { timeout: 145000 } : undefined)
      editStatus.value = image ? '连接成功，模型已生成并返回有效图片。' : '连接成功，模型已返回有效答复。'
    } else {
      if (settings.id) await http.put('/admin/providers/' + settings.id, settings)
      else await http.post('/admin/providers', settings)
      editor.value?.close()
      status.value = settings.id ? '供应商设置已保存。' : '供应商已保存，可在列表点击「启动」。'
      await load()
    }
  } catch (reason) {
    editError.value = (reason as Error).message
  } finally {
    busy.value = ''
  }
}

async function manage(supplier: Supplier, action: 'use' | 'enable' | 'disable' | 'delete') {
  if (busy.value) return
  if (action === 'delete' && !window.confirm('删除供应商「' + supplier.name + '」及其凭证？')) return
  busy.value = action
  error.value = ''
  status.value = ''
  const url = '/admin/providers/' + supplier.id
  try {
    if (action === 'delete') await http.delete(url)
    else await http.post(url + '/' + action)
    status.value = supplier.name + ({ use: '已设为首选。', enable: '已启动。', disable: '已暂停。', delete: '已删除。' }[action])
    await load()
  } catch (reason) {
    error.value = (reason as Error).message
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section class="panel" :aria-busy="loading">
    <div class="row between">
      <h2>模型供应商</h2>
      <button class="primary" type="button" :disabled="!!busy" @click="open()"><ZIcon n="plus" />添加供应商</button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="status" role="status">{{ status }}</p>
    <p v-if="loading && !suppliers.length" role="status">正在加载供应商</p>
    <p v-else-if="!error && !suppliers.length">添加 OpenAI 兼容的对话或图像生成供应商。</p>
    <ul v-if="suppliers.length" class="stack">
      <li v-for="supplier in suppliers" :key="supplier.id" class="panel">
        <div class="row between">
          <div>
            <strong>{{ supplier.name }}</strong>
            <div><small>{{ supplier.base_url }}</small></div>
            <div>{{ supplier.model }}</div>
            <small>{{ supplier.capability === 'image' ? '图像生成' : '对话生成' }} · {{ supplier.enabled ? (supplier.preferred ? '运行中 · 首选' : '运行中') : '已暂停' }}</small>
          </div>
          <div class="row">
            <button v-if="supplier.enabled && !supplier.preferred" type="button" :disabled="!!busy"
              @click="manage(supplier, 'use')">设为首选</button>
            <button v-if="supplier.enabled" type="button" class="ghost" :disabled="!!busy"
              @click="manage(supplier, 'disable')">暂停</button>
            <button v-else type="button" :disabled="!!busy" @click="manage(supplier, 'enable')">启动</button>
            <button type="button" class="ghost" :disabled="!!busy" @click="open(supplier)">编辑</button>
            <button type="button" class="ghost" :disabled="!!busy"
              @click="manage(supplier, 'delete')">删除</button>
          </div>
        </div>
      </li>
    </ul>
  </section>

  <dialog ref="editor" class="dialog" aria-labelledby="provider-editor-heading"
    @cancel.prevent="!busy && editor?.close()" @close="form.apiKey = ''">
    <div class="row between">
      <h2 id="provider-editor-heading">{{ form.id ? '编辑供应商' : '添加供应商' }}</h2>
      <button type="button" class="ghost" :disabled="!!busy" @click="editor?.close()">关闭</button>
    </div>
    <form class="zx-dialog-body" @submit.prevent="submit('save')">
      <div v-if="!form.id" class="field">
        <label for="supplier-template">供应商模板</label>
        <select id="supplier-template" v-model="form.preset" :disabled="!!busy" @change="applyPreset">
          <option value="">自定义（OpenAI 兼容）</option>
          <option v-for="preset in presets" :key="preset.id" :value="preset.id">{{ preset.name }}</option>
        </select>
      </div>
      <div class="field">
        <label for="supplier-name">供应商名称</label>
        <input id="supplier-name" v-model="form.name" :readonly="!!busy" maxlength="80" required placeholder="例如 我的 DeepSeek">
      </div>
      <div class="field">
        <label for="supplier-url">接口地址（Base URL）</label>
        <input id="supplier-url" v-model="form.baseUrl" :readonly="!!busy" maxlength="300" required
          placeholder="例如 https://api.deepseek.com/v1" @input="changeConnection">
      </div>
      <div class="field">
        <label for="supplier-key">API Key</label>
        <input id="supplier-key" v-model="form.apiKey" type="password" autocomplete="new-password"
          :readonly="!!busy" :required="!form.id" maxlength="4096"
          :placeholder="form.id ? '留空保留现有 Key' : '粘贴供应商控制台生成的 Key'" @input="changeConnection">
      </div>
      <div class="field">
        <label for="supplier-model">模型 ID</label>
        <input id="supplier-model" v-model="form.model" :readonly="!!busy" maxlength="150" required
          placeholder="例如 deepseek-chat 或 gpt-image-2.6" @input="changeModel">
        <select v-if="choices.length" aria-label="选择已获取的模型" v-model="form.model"
          :disabled="!!busy" @change="changeModel">
          <option value="" disabled>选择一个模型</option>
          <option v-for="model in choices" :key="model" :value="model">{{ model }}</option>
        </select>
        <button type="button" :disabled="!!busy" @click="submit('discover')">
          {{ busy === 'discover' ? '正在获取' : '获取模型列表' }}
        </button>
        <small>也可直接粘贴供应商控制台提供的模型 ID。</small>
      </div>
      <div class="field">
        <label for="supplier-capability">模型用途</label>
        <select id="supplier-capability" v-model="form.capability" :disabled="!!busy" @change="changeModel">
          <option value="chat">对话生成（子期、歌词及创作方案）</option>
          <option value="image">图像生成（歌曲封面）</option>
        </select>
      </div>
      <label v-if="form.capability === 'chat'"><input type="checkbox" v-model="form.jsonOutput" :disabled="!!busy" @change="clearTest">支持 JSON 输出（用于作词、子期和结构化创作）</label>
      <small v-else>测试会通过 Images Generations 接口生成一张测试图，可能消耗供应商额度。</small>
      <p v-if="editError" role="alert">{{ editError }}</p>
      <p v-if="editStatus" role="status">{{ editStatus }}</p>
      <div class="row">
        <button type="button" :disabled="!!busy" @click="submit('test')">{{ busy === 'test' ? '正在测试' : '测试连接' }}</button>
        <button type="submit" class="primary" :disabled="!!busy">{{ busy === 'save' ? '正在保存' : '保存供应商' }}</button>
      </div>
    </form>
  </dialog>
</template>
