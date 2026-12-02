<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import { api } from '../api'

const router = useRouter()
const store = useStore()
const sessionId = ref<string | null>(null)
const messages = ref<{role: string; content: string}[]>([])
const input = ref('')
const busy = ref(false)
const chatBox = ref<HTMLElement | null>(null)

const quickPrompts = [
  '我想写一首关于思乡的歌',
  '帮我策划一首战争题材的史诗歌曲',
  '写一首适合我声线的爱情歌',
  '我想赞美远方的山河',
]

async function scrollBottom() {
  await nextTick()
  if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight
}

onMounted(async () => {
  try {
    const res: any = await api.createSession({ title: '创作策划' })
    sessionId.value = res.session.id
    messages.value = [{
      role: 'assistant',
      content: '你好，我是子期，你的音乐知己。告诉我你想写什么——一个题材、一段情绪、一个故事，我来帮你梳理成创作方案。',
    }]
    scrollBottom()
  } catch {}
})

async function send(text?: string) {
  const msg = (text || input.value).trim()
  if (!msg || !sessionId.value || busy.value) return
  messages.value.push({ role: 'user', content: msg })
  input.value = ''
  busy.value = true
  await scrollBottom()
  try {
    const res: any = await api.chat(sessionId.value, msg)
    messages.value.push({ role: 'assistant', content: res.reply })
  } catch (e: any) {
    messages.value.push({ role: 'assistant', content: `抱歉，出了点问题：${e.message}` })
  } finally {
    busy.value = false
    scrollBottom()
  }
}
</script>

<template>
  <div class="ziqi">
    <div class="zx-card ziqi-card">
      <div class="ziqi-header">
        <div class="ziqi-avatar">子</div>
        <div>
          <h3 class="zx-card-title" style="margin:0">子期 · 创作策划</h3>
          <p class="zx-card-sub" style="margin:0">闻弦知意，帮你把灵感变成创作方案</p>
        </div>
      </div>
      <div class="chat-box" ref="chatBox">
        <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
          <div class="msg-avatar">{{ m.role === 'assistant' ? '子' : (store.user?.display_name||'我')[0] }}</div>
          <div class="msg-bubble">{{ m.content }}</div>
        </div>
        <div v-if="busy" class="msg assistant">
          <div class="msg-avatar">子</div>
          <div class="msg-bubble"><span class="zx-spinner"></span> 正在思考…</div>
        </div>
      </div>
      <div class="quick-prompts">
        <span v-for="q in quickPrompts" :key="q" class="zx-tag clickable" @click="send(q)">{{ q }}</span>
      </div>
      <div class="input-row">
        <input v-model="input" class="zx-input" placeholder="把你的灵感告诉我…" @keyup.enter="send()" />
        <button class="zx-btn zx-btn-primary" :disabled="busy || !input.trim()" @click="send()">发送</button>
      </div>
      <div class="zx-between" style="margin-top:14px">
        <span class="zx-hint">方案清晰后，可到创作工坊生成完整歌曲</span>
        <button class="zx-btn zx-btn-gold btn-sm" @click="router.push('/create')">进入创作工坊 →</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ziqi { max-width: 900px; margin: 0 auto; }
.ziqi-card { height: calc(100vh - 160px); display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.ziqi-header { display: flex; align-items: center; gap: 14px; padding: 18px 24px; border-bottom: 1px solid var(--zx-line); background: linear-gradient(90deg, var(--zx-jade-pale), #fff); }
.ziqi-avatar { width: 46px; height: 46px; border-radius: 50%; background: linear-gradient(135deg, var(--zx-jade), var(--zx-gold)); color: #fff; display: grid; place-items: center; font-family: var(--zx-font-serif); font-size: 22px; }
.chat-box { flex: 1; overflow-y: auto; padding: 24px; }
.msg { display: flex; gap: 10px; margin-bottom: 18px; }
.msg.user { flex-direction: row-reverse; }
.msg-avatar { width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0; background: var(--zx-jade-pale); color: var(--zx-jade); display: grid; place-items: center; font-size: 13px; }
.msg.user .msg-avatar { background: var(--zx-gold-pale); color: #8A6B2F; }
.msg-bubble { max-width: 72%; padding: 12px 16px; border-radius: 14px; background: var(--zx-surface-2); line-height: 1.7; font-size: 14px; white-space: pre-wrap; }
.msg.assistant .msg-bubble { background: var(--zx-jade-pale); border-top-left-radius: 4px; }
.msg.user .msg-bubble { background: var(--zx-gold-pale); border-top-right-radius: 4px; }
.quick-prompts { display: flex; gap: 8px; flex-wrap: wrap; padding: 0 24px 12px; }
.input-row { display: flex; gap: 10px; padding: 0 24px 12px; }
.input-row .zx-btn { flex-shrink: 0; }
@media (max-width: 640px) { .ziqi-card { height: calc(100vh - 130px); } .msg-bubble { max-width: 85%; } }
</style>
