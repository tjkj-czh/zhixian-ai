<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import { ApiError, http } from '../../api/http'
import { onSessionReset } from '../../api/session'
import { setAssistantBrief } from '../../stores/creationHandoff'
import type { AgentSession, AgentSessionSummary } from '../../types'

const router = useRouter()
const sessions = ref<AgentSessionSummary[]>([])
const active = shallowRef<AgentSession | null>(null)
const chatInput = ref('')
const editor = ref<HTMLTextAreaElement | null>(null)
const latest = ref<HTMLDivElement | null>(null)
const operation = ref<'loading' | 'creating' | 'switching' | 'sending' | null>(null)
const error = ref('')
const listError = ref(false)
const controller = new AbortController()
const drafts = new Map<string, string>()
const retries = new Map<string, { id: string; text: string }>()
const brief = computed(() => active.value?.brief)
const engine = computed(() => {
  if (active.value?.engine === 'llm') return '模型引擎'
  if (active.value?.engine === 'template') return '本地规则'
  return active.value?.messages.length ? '历史引擎未记录' : '等待首条回复'
})
const engineLabels = { llm: '模型引擎', template: '本地规则' }

watch(chatInput, value => {
  if (!active.value) return
  drafts.set(active.value.id, value)
  const recent = retries.get(active.value.id)
  if (recent && recent.text !== value.trim()) retries.delete(active.value.id)
})

function showError(reason: unknown, fallback: string) {
  if (controller.signal.aborted) return
  if (reason instanceof ApiError && reason.status) error.value = reason.message
  else error.value = fallback
}

function select(session: AgentSession) {
  active.value = session
  chatInput.value = drafts.get(session.id) || ''
}

async function load() {
  if (operation.value) return
  operation.value = 'loading'
  error.value = ''
  listError.value = false
  try {
    const { data } = await http.get<{ sessions: AgentSessionSummary[] }>('/assistant/sessions', { signal: controller.signal })
    if (controller.signal.aborted) return
    sessions.value = data.sessions
  } catch (reason) {
    listError.value = true
    showError(reason, '无法读取会话列表，请检查网络后重试。')
  } finally {
    operation.value = null
  }
  if (sessions.value[0] && !active.value) await switchTo(sessions.value[0].id)
}

function remember(session: AgentSession) {
  sessions.value = [{ id: session.id, title: session.title, updated_at: session.updated_at },
    ...sessions.value.filter(item => item.id !== session.id)]
}

async function switchTo(id: string) {
  if (operation.value || active.value?.id === id) return
  operation.value = 'switching'
  error.value = ''
  try {
    const { data } = await http.get<{ session: AgentSession }>('/assistant/sessions/' + encodeURIComponent(id),
      { signal: controller.signal })
    if (!controller.signal.aborted) select(data.session)
  } catch (reason) {
    showError(reason, '无法读取该会话，请检查网络后重试。')
  } finally {
    operation.value = null
  }
}

function shortTitle(title: string) {
  const characters = Array.from(title)
  return characters.length <= 11 ? title : characters.slice(0, 10).join('') + '…'
}

function changeSession(event: Event) {
  const field = event.target as HTMLSelectElement
  const id = field.value
  field.value = active.value?.id ?? ''
  void switchTo(id)
}

async function create() {
  if (operation.value) return
  operation.value = 'creating'
  error.value = ''
  try {
    const { data } = await http.post<{ session: AgentSession }>('/assistant/sessions', {}, { signal: controller.signal })
    if (controller.signal.aborted) return
    remember(data.session)
    select(data.session)
    await nextTick()
    editor.value?.focus()
  } catch (reason) {
    showError(reason, '新建会话失败，请检查网络后重试。')
  } finally {
    operation.value = null
  }
}

async function send() {
  const session = active.value
  const text = chatInput.value.trim()
  if (operation.value || !session || !text) return
  const retry = retries.get(session.id)
  const id = retry?.text === text ? retry.id : crypto.randomUUID()
  retries.set(session.id, { id, text })
  operation.value = 'sending'
  error.value = ''
  try {
    const { data } = await http.post<{ session: AgentSession }>(
      '/assistant/sessions/' + encodeURIComponent(session.id) + '/chat',
      { message: text, request_id: id }, { signal: controller.signal, timeout: 30000 },
    )
    if (controller.signal.aborted) return
    retries.delete(session.id)
    drafts.delete(session.id)
    remember(data.session)
    select(data.session)
    await nextTick()
    latest.value?.scrollIntoView?.({ block: 'nearest' })
  } catch (reason) {
    showError(reason, '消息未确认送达，内容已保留。请检查网络后重试。')
  } finally {
    operation.value = null
  }
}

function keyboardSend(event: KeyboardEvent) {
  if (event.key !== 'Enter' || (!event.ctrlKey && !event.metaKey) || event.isComposing) return
  event.preventDefault()
  void send()
}

function continueWriting() {
  if (!brief.value || operation.value) return
  setAssistantBrief(brief.value)
  void router.push({ name: 'create' })
}

onMounted(load)
function cleanup() {
  controller.abort()
  sessions.value = []
  active.value = null
  chatInput.value = ''
  error.value = ''
  drafts.clear()
  retries.clear()
}
const stop = onSessionReset(cleanup)
onUnmounted(() => { stop(); cleanup() })
</script>

<template>
  <ZWorkbench page="create-chat">
    <section class="banner"><h1>子期 · AI 音乐创作</h1><p>每个故事，都值得一首歌。</p></section>
    <ZProgress page="create-chat" />
    <div class="split">
      <aside class="panel">
        <h3>历史会话</h3>
        <p v-if="operation === 'loading'" role="status">正在读取会话…</p>
        <button v-if="listError" type="button" :disabled="!!operation" @click="load">重新读取</button>
        <p v-else-if="!sessions.length && operation !== 'loading'">还没有会话</p>
        <div v-else-if="sessions.length" class="field">
          <label for="ziqi-session">选择会话</label>
          <select id="ziqi-session" :value="active?.id ?? ''" :disabled="!!operation" @change="changeSession">
            <option value="" disabled>请选择一段会话</option>
            <option v-for="item in sessions" :key="item.id" :value="item.id" :title="item.title">{{ shortTitle(item.title) }}</option>
          </select>
        </div>
      </aside>
      <section class="panel chat">
        <div class="row between">
          <h3>子期 · 创作助手</h3>
          <button type="button" data-action="reset-chat" :disabled="!!operation" @click="create"><ZIcon n="plus" />新对话</button>
        </div>
        <div v-if="!active?.messages.length" class="msg">你好，我是子期。说说你想写的故事，或者想让这首歌听起来是什么样。</div>
        <div v-if="active" role="log" aria-label="子期会话消息">
          <div v-for="(turn, i) in active.messages" :key="i" class="msg" :class="{ user: turn.role === 'user' }">
            <small v-if="turn.role === 'assistant' && turn.engine">{{ engineLabels[turn.engine] }}</small>
            <div v-for="(paragraph, index) in turn.content.split('\n')" :key="index">{{ paragraph }}</div>
          </div>
          <div ref="latest"></div>
        </div>
        <div v-if="error" class="notice" role="alert">{{ error }}</div>
        <div v-if="active" class="composer">
          <textarea id="chatInput" ref="editor" v-model="chatInput" maxlength="2000" aria-label="发给子期的消息"
            :disabled="!!operation" placeholder="输入你的故事或修改意见…" @keydown="keyboardSend"></textarea>
          <div class="row between">
            <small role="status">{{ operation === 'sending' ? '子期正在回复…' : engine }}</small>
            <button type="button" class="primary" data-action="chat" :disabled="!!operation || !chatInput.trim()" @click="send">
              <ZIcon n="arrow" />发送
            </button>
          </div>
        </div>
        <p v-else-if="operation !== 'loading' && !error" role="status">{{ operation === 'creating' ? '正在新建会话…' : '新建会话后开始创作对话' }}</p>
      </section>
      <aside class="panel">
        <h3>创作方案预览</h3>
        <template v-if="brief">
          <p>题材 · {{ brief.topic }}</p>
          <p>情绪 · {{ brief.mood }}</p>
          <p>曲风 · {{ brief.style }}</p>
          <div class="notice">{{ brief.clues }}</div>
        </template>
        <p v-else>对话中明确创作方向后会显示方案。</p>
        <button type="button" class="primary" data-action="use-creative-brief" :disabled="!brief || !!operation" @click="continueWriting">
          <ZIcon n="spark" />带入创作工坊
        </button>
      </aside>
    </div>
  </ZWorkbench>
</template>
