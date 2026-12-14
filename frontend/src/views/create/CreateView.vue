<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { clearHandoff, loadHandoff, takeAssistantBrief } from '../../stores/creationHandoff'
import type { CreationHandoff, CreativeBrief, VoiceProfile } from '../../types'
import ZIcon from '../../components/ZIcon.vue'
import ZField from '../../components/ZField.vue'
import ZProjectAudio from '../../components/ZProjectAudio.vue'
import { createForm } from '../../stores/catalog'
import { useAuthStore } from '../../stores/auth'
import { http } from '../../api/http'
import { onSessionReset } from '../../api/session'
import { pollCreation, taskLabel, taskActive, type CreationTask } from '../../api/creationTasks'

/** AI 创作工坊（引擎 v2create() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const STEPS: Array<[string, string, string]> = [
  ['pen', '创作主题', '选择题材与风格'],
  ['list', '灵感描述', '输入故事或关键词'],
  ['mic', '声音适配', '根据音域与音色编曲'],
  ['music', '生成样带', '试听并保存作品'],
]
const THEMES = ['爱情', '思乡', '风景', '战争', '励志', '赞美', '自定义']

const styles = ['自动匹配', '国风民谣', '国风 · 抒情', '流行', '民谣', '史诗交响', '史诗战歌', '摇滚', 'R&B',
  '巴萨诺瓦', '电子舞曲', 'Lo-fi 嘻哈', '纯音乐']
const tempos = ['自动匹配', '中速 (70–90 BPM)', '慢速 (50–70 BPM)', '快速 (100–140 BPM)']
const handoff = ref<CreationHandoff | null>(null)
const assistantBrief = ref<CreativeBrief | null>(null)
const profiles = ref<VoiceProfile[]>([])
const handoffError = ref('')
const auth = useAuthStore()
const generating = ref(false)
const vocalsAvailable = ref(false)
const failure = ref('')
const task = ref<CreationTask>()
let submission: { body: string; key: string } | undefined
type Composition = {
  id: string
  title: string
  midi_url: string | null
  head_version_id: string
  lyrics?: { sections?: { type: string; lines: (string | { text: string })[] }[] }
  score?: { tracks: { name: string }[] } | null
  spec: { key: string; mode: 'major' | 'minor'; tempo: number; meter: string; genre: string }
  arrangement?: { composer: string; voice_fit?: { profile_id: string | null; basis: string[] } } | null
  synth?: { audio_kind?: string }
}
const result = ref<Composition | null>(null)
const controller = new AbortController()
let original: Pick<typeof createForm, 'theme' | 'style' | 'bpm' | 'tempo' | 'key'> | undefined
const themes = computed(() => [...new Set([...THEMES, ...(handoff.value ? [handoff.value.topic] : []),
  ...(assistantBrief.value ? [assistantBrief.value.topic] : [])])])
const styleOptions = computed(() => [...new Set([...styles, ...(handoff.value ? [handoff.value.recommended_style] : []),
  ...(assistantBrief.value ? [assistantBrief.value.style] : [])])])
const moodOptions = computed(() => [...new Set(['按提示词', '温暖 · 怀念', '深情 · 浪漫', '悲壮 · 激昂',
  '宁静 · 治愈', '欢乐 · 轻快', ...(assistantBrief.value ? [assistantBrief.value.mood] : [])])])
const tempoOptions = computed(() => handoff.value ? [handoff.value.bpm + ' BPM', ...tempos] : tempos)
const profileOptions = computed(() => ['我的声音画像', ...profiles.value.map(profileLabel), '通用音区'])

function profileLabel(profile: VoiceProfile) {
  return `${profile.name} · ${profile.min_midi}–${profile.max_midi} · ${profiles.value.indexOf(profile) + 1}`
}

onMounted(async () => {
  const brief = takeAssistantBrief()
  if (brief) {
    assistantBrief.value = brief
    Object.assign(createForm, { theme: brief.topic, mood: brief.mood, style: brief.style, story: brief.clues })
  }
  void http.get<{ profiles: VoiceProfile[] }>('/voice/profiles', { signal: controller.signal })
    .then(({ data }) => { profiles.value = data.profiles })
    .catch(() => undefined)
  void http.get<{ vocal_song: boolean }>('/creation-tasks/capabilities', { signal: controller.signal })
    .then(({ data }) => { vocalsAvailable.value = data.vocal_song })
    .catch(() => undefined)
  try {
    const data = await loadHandoff(controller.signal)
    if (!data) return
    const { theme, style, bpm, tempo, key } = createForm
    original = { theme, style, bpm, tempo, key }
    handoff.value = data
    if (brief) return
    Object.assign(createForm, {
      theme: data.topic, style: data.recommended_style, bpm: data.bpm, tempo: data.bpm + ' BPM',
      key: data.key + (data.mode === 'major' ? ' 大调' : ' 小调'),
    })
  } catch (error) {
    handoffError.value = (error as Error).message
  }
})
function clearResult() {
  controller.abort()
  result.value = null
  task.value = undefined
  submission = undefined
  handoff.value = null
  assistantBrief.value = null
  profiles.value = []
  original = undefined
  generating.value = false
  failure.value = ''
}
const stop = onSessionReset(clearResult)
onUnmounted(() => { controller.abort(); stop() })
function removeHandoff() {
  clearHandoff()
  handoff.value = null
  if (original) Object.assign(createForm, original)
}

function go(to: string) { location.hash = to }

async function pollTask(id: string) {
  const finished = await pollCreation(id, controller.signal, value => { task.value = value })
  if (finished?.state === 'SUCCEEDED' && finished.project_id) {
    const { data } = await http.get<{ project: Composition }>('/projects/' + finished.project_id,
      { signal: controller.signal })
    result.value = data.project
  } else if (finished?.state === 'FAILED') {
    failure.value = finished.error || '创作失败'
  }
}

async function reconnectTask() {
  if (generating.value || !task.value) return
  generating.value = true
  failure.value = ''
  try {
    await pollTask(task.value.task_id)
  } catch (error) {
    if (!controller.signal.aborted) failure.value = (error as Error).message
  } finally {
    generating.value = false
  }
}

async function taskAction(action: 'cancel' | 'retry') {
  if (!task.value) return
  try {
    const { data } = await http.post<CreationTask>('/creation-tasks/' + task.value.task_id + '/' + action,
      null, { signal: controller.signal })
    task.value = data
    if (action === 'retry') {
      failure.value = ''
      generating.value = true
      await pollTask(data.task_id)
    }
  } catch (error) {
    if (!controller.signal.aborted) failure.value = (error as Error).message
  } finally { if (action === 'retry') generating.value = false }
}

async function generate(instrumental = true, vocal = false) {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  if (generating.value || (task.value && taskActive(task.value))) return
  const prompt = createForm.story.trim()
  if (!prompt) { failure.value = '请输入音乐创作提示词'; return }
  if (vocal && createForm.voiceFit !== '通用音区') {
    failure.value = 'AI 演唱使用引擎音色，请先将声音适配切换为「通用音区」。'
    return
  }
  if (vocal && createForm.mode === '本地创作') {
    failure.value = '完整演唱歌词需要对话模型，请选择智能或专业创作。'
    return
  }
  const profile = createForm.voiceFit === '我的声音画像' ? handoff.value : null
  const selectedProfile = profiles.value.find(item => profileLabel(item) === createForm.voiceFit)
  const selectedTempo = createForm.tempo.match(/^(\d+) BPM$/)
  const bpm = selectedTempo ? Number(selectedTempo[1])
    : ({ [tempos[1]!]: 80, [tempos[2]!]: 60, [tempos[3]!]: 120 }[createForm.tempo])
  generating.value = true
  failure.value = ''
  result.value = null
  const request = {
      topic: createForm.theme, clues: prompt, style: createForm.style,
      mood: createForm.mood === '按提示词' ? '' : createForm.mood, bpm,
      route: createForm.mode === '本地创作' ? 'local' : createForm.mode === '专业创作' ? 'professional' : 'fast',
      instrumental, vocal,
      use_latest_profile: !selectedProfile && createForm.voiceFit === '我的声音画像',
      ...(selectedProfile && { voice_profile_id: selectedProfile.id, profile_version: selectedProfile.profile_version }),
      ...(profile && { voice_profile_id: profile.voice_profile_id, profile_version: profile.profile_version,
        min_midi: profile.min_midi, max_midi: profile.max_midi, comfortable_range: profile.comfortable_range,
        key: profile.key, mode: profile.mode }),
  }
  const body = JSON.stringify(request)
  if (submission?.body !== body) submission = { body, key: crypto.randomUUID() }
  try {
    const { data } = await http.post<CreationTask>('/creation-tasks/compose', request,
      { signal: controller.signal, headers: { 'Idempotency-Key': submission.key } })
    if (controller.signal.aborted) return
    submission = undefined
    task.value = data
    await pollTask(data.task_id)
  } catch (error) {
    if (!controller.signal.aborted && (error as { code?: string }).code !== 'session_changed') {
      failure.value = (error as Error).message
    }
  } finally {
    generating.value = false
  }
}
</script>

<template>
  <div class="z-create-page">
    <div class="z-create-banner"><h1>AI 创作工坊</h1><p>你的灵感，我们为你谱成歌</p></div>
    <div class="z-create-steps">
      <div v-for="([i, t, d], n) in STEPS" :key="t" :class="{ on: n === 0 }"><ZIcon :n="i" /><b>{{ t }}</b><small>{{ d }}</small></div>
    </div>
    <section v-if="handoff" class="panel">
      <h3>已带入的声音参数</h3>
      <p>{{ handoff.topic }} · {{ handoff.recommended_style }} · {{ handoff.bpm }} BPM · {{ createForm.key }}</p>
      <p>音域约束 {{ handoff.min_midi }}–{{ handoff.max_midi }} MIDI · 舒适音区 {{ handoff.comfortable_range.min_note ?? '未测量' }}<template v-if="handoff.comfortable_range.max_note">–{{ handoff.comfortable_range.max_note }}</template></p>
      <p>规则适配分 {{ Math.round(handoff.rule_score * 100) }} / 100 · 画像版本 {{ handoff.profile_version }}</p>
      <p v-for="reason in handoff.basis" :key="reason" class="muted">{{ reason }}</p>
      <button data-action="clear-handoff" @click="removeHandoff"><ZIcon n="x" />清除声音参数</button>
    </section>
    <div v-if="handoffError" class="notice">{{ handoffError }}</div>
    <section class="z-create-card">
      <div class="z-create-left">
        <h3>创作主题 <em>必填</em></h3>
        <div class="z-create-themes">
          <button v-for="t in themes" :key="t" :class="{ on: createForm.theme === t }" :data-action="'chip:theme:' + t" @click="createForm.theme = t">{{ t }}</button>
        </div>
        <h3>音乐创作提示词 <em>必填</em></h3>
        <textarea v-model="createForm.story" data-state="story" id="v2story" maxlength="500" placeholder="讲述你的故事、人物、场景和情感..."></textarea>
        <small class="z-charcount" id="v2count">{{ createForm.story.length }}/500</small>
        <div class="z-create-foot">
          <span><ZIcon n="wave" /> 你的声音档案将用于个性化音乐适配</span>
          <a href="#report">查看声音档案 ›</a>
        </div>
      </div>
      <div class="z-create-settings">
        <h3>风格与设置</h3>
        <ZField label="音乐风格" name="style" :vals="styleOptions" />
        <ZField label="情感基调" name="mood" :vals="moodOptions" />
        <ZField label="歌曲节奏" name="tempo" :vals="tempoOptions" />
        <ZField label="声音适配" name="voiceFit" :vals="profileOptions" />
        <ZField label="创作模式" name="mode" :vals="['智能创作', '专业创作', '本地创作']" />
        <div class="z-create-buttons">
          <button class="z-teal" data-action="generate-composition" :disabled="generating || !!(task && taskActive(task))" @click="generate()">
            <ZIcon n="music" />生成器乐样带
          </button>
          <button class="z-outline" data-action="generate-song" :disabled="generating || !!(task && taskActive(task))" @click="generate(false)">生成歌词与配乐</button>
          <button class="z-outline" :disabled="!vocalsAvailable || generating || !!(task && taskActive(task))"
            @click="generate(false, true)">生成 AI 演唱版</button>
          <button class="z-outline" data-action="go:create-chat" @click="go('create-chat')"><ZIcon n="spark" />与子期对话</button>
        </div>
        <small v-if="vocalsAvailable">AI 演唱使用引擎音色。声音画像可用于器乐样带和歌词配乐的旋律音区。</small>
        <small v-else>演唱引擎当前不可用。可先生成器乐样带或歌词与配乐。</small>
        <div v-if="task" class="notice">
          <p role="status">{{ taskLabel(task) }} · {{ task.progress }}%</p>
          <progress :value="task.progress" max="100" aria-label="创作进度"></progress>
          <button v-if="taskActive(task)" type="button" @click="taskAction('cancel')">取消任务</button>
          <button v-if="taskActive(task) && !generating" type="button" @click="reconnectTask">继续读取进度</button>
          <button v-if="task.state === 'FAILED' || task.state === 'CANCELED'" type="button" :disabled="generating" @click="taskAction('retry')">重试任务</button>
          <a href="#projects">查看创作任务 ›</a>
        </div>
        <div v-if="failure" class="notice" role="alert">{{ failure }}</div>
        <section v-if="result" class="panel" aria-live="polite">
          <h3>{{ result.title }}</h3>
          <p>{{ result.spec.genre }} · {{ result.spec.key }} {{ result.spec.mode === 'major' ? '大调' : '小调' }} · {{ result.spec.tempo }} BPM · {{ result.spec.meter }}</p>
          <small v-if="result.synth?.audio_kind === 'vocal_mix'">AI 演唱版 · 引擎音色</small>
          <small v-else>器乐试听 · {{ result.arrangement?.composer === 'llm' ? '模型作曲方案' : '本地作曲规则' }}</small>
          <p v-if="result.arrangement?.voice_fit && !result.arrangement.voice_fit.profile_id && createForm.voiceFit !== '通用音区'">当前没有可用声音画像。完成声音测评后可生成个性化版本。<a href="#voice">声音实验室 ›</a></p>
          <p v-for="reason in result.arrangement?.voice_fit?.basis" :key="reason" class="muted">{{ reason }}</p>
          <p v-if="result.score">{{ result.score.tracks.map(track => track.name).join(' · ') }}</p>
          <section v-for="(section, i) in result.lyrics?.sections" :key="i">
            <h3>{{ section.type }}</h3><p v-for="(line, j) in section.lines" :key="j">{{ typeof line === 'string' ? line : line.text }}</p>
          </section>
          <ZProjectAudio :key="result.id" :project-id="result.id" :version-id="result.head_version_id" :title="result.title" :has-midi="!!result.midi_url" />
          <a href="#projects">已保存到我的作品 ›</a>
        </section>
      </div>
    </section>
  </div>
</template>
