<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'
import { pollCreation, taskActive, taskLabel, type CreationTask } from '../api/creationTasks'
import type { Project } from '../types'
import { revisionRequestsVocals } from '../lib/revision'
import ZProjectAudio from './ZProjectAudio.vue'
import ZProjectCover from './ZProjectCover.vue'
import './projectDetails.css'

const props = defineProps<{ projectId: string }>()
const emit = defineEmits<{ updated: [project: Project]; close: [] }>()
const project = ref<Project>()
const draft = ref('')
const instruction = ref('')
const pending = ref(false)
const error = ref('')
const task = ref<CreationTask>()
const taskVersion = computed(() => project.value?.versions?.find(version => version.id === task.value?.result.version_id))
const taskVerified = computed(() => task.value?.state !== 'SUCCEEDED' || !!taskVersion.value)
const coverSubmitting = ref(false)
const coverError = ref('')
const coverRunning = computed(() => ['QUEUED', 'RUNNING'].includes(project.value?.cover_state ?? ''))
let submission: { body: string; key: string } | undefined
let coverTimer: number | undefined
const controller = new AbortController()
const endpoint = computed(() => '/projects/' + encodeURIComponent(props.projectId))

async function refresh(expectedVersionId?: string) {
  const { data } = await http.get<{ project: Project }>(endpoint.value, { signal: controller.signal })
  if (expectedVersionId && !data.project.versions?.some(version => version.id === expectedVersionId)) {
    throw new Error('修改任务已结束，但未读取到对应的新版本，请重新读取')
  }
  project.value = data.project
  draft.value = (data.project.lyrics?.sections ?? []).map(section =>
    '[' + section.type + ']\n' + section.lines.map(line => typeof line === 'string' ? line : line.text).join('\n')
  ).join('\n\n')
  emit('updated', data.project)
}

type CoverStatus = Pick<Project, 'has_cover' | 'cover_state' | 'cover_error'>

function applyCoverStatus(data: CoverStatus) {
  if (!project.value) return
  project.value = { ...project.value, has_cover: data.has_cover, cover_state: data.cover_state,
    cover_error: data.cover_error }
  if (data.has_cover) emit('updated', project.value)
}

async function updateCover(submit: boolean) {
  try {
    if (submit) {
      coverSubmitting.value = true
      coverError.value = ''
      const { data } = await http.post<CoverStatus>(endpoint.value + '/cover', null, { signal: controller.signal })
      applyCoverStatus(data)
    } else {
      const { data } = await http.get<CoverStatus>(endpoint.value + '/cover/status', { signal: controller.signal })
      coverError.value = ''
      applyCoverStatus(data)
    }
  } catch (err) {
    if (!controller.signal.aborted) coverError.value = (err as Error).message
  } finally {
    coverSubmitting.value = false
    scheduleCoverPoll()
  }
}

function scheduleCoverPoll() {
  window.clearTimeout(coverTimer)
  if (coverRunning.value && !controller.signal.aborted) {
    coverTimer = window.setTimeout(() => void updateCover(false), 3000)
  }
}

async function run(action: () => Promise<unknown>) {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try { await action() } catch (err) {
    if (!controller.signal.aborted) error.value = (err as Error).message
  } finally { pending.value = false }
}

async function followRevision(job: CreationTask, baseVersionId?: string | null) {
  task.value = job
  const finished = taskActive(job)
    ? await pollCreation(job.task_id, controller.signal, value => { task.value = value }) : job
  if (!finished) return
  if (finished.state !== 'SUCCEEDED') throw new Error(finished.error || '修改任务已结束')
  if (!finished.result.version_id) throw new Error('修改任务未返回新版本，请重新读取')
  if (finished.result.version_id === baseVersionId) throw new Error('修改任务返回了原版本，未生成新版本，请重新读取')
  await refresh(finished.result.version_id)
}

async function restoreRevision() {
  const { data } = await http.get<{ tasks: CreationTask[] }>('/creation-tasks',
    { signal: controller.signal, params: { project_id: props.projectId } })
  const jobs = data.tasks.filter(job => job.task_type === 'revise' && job.project_id === props.projectId)
  const latest = jobs.find(taskActive) || jobs[0]
  if (!latest) return
  if (taskActive(latest)) await followRevision(latest)
  else {
    task.value = latest
    if (latest.state === 'FAILED' || latest.state === 'CANCELED') error.value = latest.error || '修改任务已结束'
    else if (!taskVersion.value) await followRevision(latest)
  }
}

async function loadDetails() {
  await refresh()
  await restoreRevision()
}

function edit(useInstruction: boolean, vocal = false) {
  return run(async () => {
    task.value = undefined
    const data: Record<string, unknown> = { base_version_id: project.value?.head_version_id }
    if (useInstruction) {
      data.instruction = instruction.value.trim() || '沿用原始创作需求，重新打磨歌词、旋律和段落推进，生成完整的 AI 演唱版'
      if (vocal || revisionRequestsVocals(String(data.instruction))) data.vocal = true
    } else {
      const sections: { type: string; lines: string[] }[] = []
      for (const line of draft.value.split('\n').map(item => item.trim()).filter(Boolean)) {
        if (line.startsWith('[') && line.endsWith(']')) sections.push({ type: line.slice(1, -1), lines: [] })
        else {
          if (!sections.length) sections.push({ type: '主歌', lines: [] })
          sections.at(-1)!.lines.push(line)
        }
      }
      if (!sections.length || sections.some(section => !section.lines.length || !section.type.trim())) {
        throw new Error('每个歌词段落至少需要一句歌词')
      }
      data.sections = sections
    }
    const body = JSON.stringify(data)
    if (submission?.body !== body) submission = { body, key: crypto.randomUUID() }
    const job = await http.post<CreationTask>('/creation-tasks' + endpoint.value + '/revise', data,
      { signal: controller.signal, headers: { 'Idempotency-Key': submission.key } })
    submission = undefined
    await followRevision(job.data, data.base_version_id as string | null | undefined)
    instruction.value = ''
  })
}

function activate(id: string) {
  return run(async () => {
    await http.post(endpoint.value + '/versions/' + encodeURIComponent(id) + '/activate', null,
      { signal: controller.signal })
    await refresh()
  })
}

watch(() => props.projectId, () => { void run(loadDetails) }, { immediate: true })
watch(coverRunning, scheduleCoverPoll)
const stop = onSessionReset(() => { controller.abort(); project.value = undefined; draft.value = ''; instruction.value = '' })
onUnmounted(() => { stop(); controller.abort(); window.clearTimeout(coverTimer) })
</script>

<template>
  <section class="stack project-details" aria-label="作品详情">
    <div class="row between">
      <button type="button" @click="emit('close')">返回作品列表</button>
      <span v-if="project" class="muted">{{ project.topic }} · {{ project.synth?.audio_kind === 'vocal_mix' ? 'AI 演唱版' : '器乐版' }}</span>
    </div>
    <div v-if="error" class="notice" role="alert">{{ error }} <button type="button" @click="run(loadDetails)">重新读取</button></div>
    <p v-if="pending" role="status">正在处理作品…</p>
    <template v-if="project">
      <div class="grid2 project-detail-grid">
      <aside class="stack project-overview">
        <ZProjectAudio v-if="project.head_version_id" presentation="record" :project-id="project.id"
          :version-id="project.head_version_id" :title="project.title" :has-midi="!!project.midi_url">
          <template #cover><ZProjectCover :project-id="project.id" :title="project.title" :has-cover="project.has_cover" /></template>
          <template #info>
            <h3>{{ project.title }} · V{{ project.version_no }}</h3>
            <p v-if="project.spec" class="muted">{{ project.spec.genre }} · {{ project.spec.key }} {{ project.spec.mode === 'minor' ? '小调' : '大调' }} · {{ project.spec.tempo }} BPM</p>
            <p v-if="project.audio_url" class="muted">{{ project.synth?.audio_kind === 'vocal_mix' ? 'AI 演唱 · 引擎音色' : '器乐试听' }}</p>
            <p v-if="project.instruments?.length" class="muted project-instruments">{{ project.instruments.join(' · ') }}</p>
            <p v-else-if="project.score?.tracks?.length" class="muted project-instruments">{{ project.score.tracks.map((track: { name: string }) => track.name).join(' · ') }}</p>
          </template>
        </ZProjectAudio>
        <div v-else class="music-card">
          <div class="art"><ZProjectCover :project-id="project.id" :title="project.title" :has-cover="project.has_cover" /></div>
          <div class="info"><h3>{{ project.title }}</h3></div>
        </div>
        <p v-if="coverRunning" role="status">正在生成歌曲封面…</p>
        <p v-if="coverError || project.cover_error" role="alert">{{ coverError || project.cover_error }}</p>
        <div v-if="!project.has_cover && !coverRunning && project.head_version_id" class="row">
          <button type="button" :disabled="coverSubmitting" @click="updateCover(true)">{{ project.cover_error ? '重试封面' : '生成歌曲封面' }}</button>
        </div>
        <div v-if="project.synth?.audio_kind !== 'vocal_mix'" class="row">
          <button type="button" :disabled="pending" @click="edit(true, true)">生成 AI 演唱版</button>
        </div>
        <section class="panel stack project-versions">
          <h3>版本</h3>
          <p v-if="task" role="status"><template v-if="!taskVerified">正在读取修改结果…</template><template v-else>{{ taskLabel(task) }}<template v-if="taskVersion"> · V{{ taskVersion.version_no }}</template> · {{ task.progress }}%</template></p>
          <ol class="project-version-list">
            <li v-for="version in project.versions" :key="version.id" class="project-version-row" :class="{ 'is-current': version.is_current }">
              <strong class="project-version-number">V{{ version.version_no }}</strong>
              <div class="project-version-description">
                <p>{{ version.change_note }}</p>
                <p v-if="version.instruments?.length" class="muted project-instruments">{{ version.instruments.join(' · ') }}</p>
              </div>
              <strong v-if="version.is_current" class="project-version-current">当前版本</strong>
              <button v-else type="button" :disabled="pending" @click="activate(version.id)">切换到 V{{ version.version_no }}</button>
            </li>
          </ol>
        </section>
      </aside>
      <section class="panel stack project-editor">
        <h3>歌词</h3>
        <div class="field">
          <label for="work-lyrics">保留 [段落名]，每行填写一句歌词</label>
          <textarea id="work-lyrics" v-model="draft" maxlength="6000" rows="12" :disabled="pending"></textarea>
        </div>
        <div class="row"><button type="button" :disabled="pending || !draft.trim()" @click="edit(false)">保存歌词为新版本</button></div>
        <div class="field">
          <label for="work-instruction">改稿要求</label>
          <textarea id="work-instruction" v-model="instruction" maxlength="500" rows="3" :disabled="pending"
            placeholder="描述歌词、曲风、配器或段落推进的修改要求"></textarea>
        </div>
        <div class="row"><button class="primary" type="button" :disabled="pending || !instruction.trim()" @click="edit(true)">生成修改版本</button></div>
      </section>
      </div>
    </template>
  </section>
</template>
