<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import ZIcon from '../components/ZIcon.vue'
import ZWorkbench from '../components/ZWorkbench.vue'
import ZProjectAudio from '../components/ZProjectAudio.vue'
import ZProjectCover from '../components/ZProjectCover.vue'
import ZProjectDetails from '../components/ZProjectDetails.vue'
import ZCreationTasks from '../components/ZCreationTasks.vue'
import type { Project } from '../types'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'
import './projects.css'

/** 我的作品：作品卡片与创作任务。 */
const FILTERS = ['全部工程', '草稿', '已完成']
const projects = ref<Project[]>([])
const selected = ref('')
const selection = ref(0)
const pending = ref(true)
const error = ref('')
const controller = new AbortController()
let coverPoll: number | undefined
const cards = computed(() => projects.value.filter(p => selection.value === 0
  || (selection.value === 1 ? p.status === 'draft' : p.status === 'finished')))
const stop = onSessionReset(() => { controller.abort(); projects.value = []; selected.value = '' })

async function refreshProjects() {
  try {
    const { data } = await http.get<{ projects: Project[] }>('/projects', { signal: controller.signal })
    if (controller.signal.aborted) return
    projects.value = data.projects
  } catch (err) {
    if (!controller.signal.aborted) error.value = (err as Error).message
  }
  window.clearTimeout(coverPoll)
  if (projects.value.some(project => ['QUEUED', 'RUNNING'].includes(project.cover_state ?? ''))) {
    coverPoll = window.setTimeout(() => void refreshProjects(), 3000)
  }
}

onMounted(async () => {
  await refreshProjects()
  pending.value = false
})
onUnmounted(() => { window.clearTimeout(coverPoll); controller.abort(); stop() })

function go(to: string) { location.hash = to }
function update(project: Project) {
  const previous = projects.value.find(existing => existing.id === project.id)
  const updated = { ...previous, ...project, has_midi: !!project.midi_url }
  projects.value = previous ? projects.value.map(existing => existing.id === project.id ? updated : existing)
    : [updated, ...projects.value]
}
</script>

<template>
  <ZWorkbench page="projects" class="projects-workbench">
    <section class="banner"><h1>我的作品</h1><p>管理原创歌曲、草稿和版本工程。</p></section>
    <ZProjectDetails v-if="selected" :key="selected" :project-id="selected" @updated="update" @close="selected = ''" />
    <div v-else class="stack project-library">
      <section class="panel stack project-collection">
      <div class="row between project-library-toolbar">
        <div class="project-library-heading">
          <h2>创作工程</h2>
          <div class="tabs" data-group="projects">
            <button v-for="(t, i) in FILTERS" :key="t" :class="{ selected: i === selection }" :data-action="'chip:projects:' + t" @click="selection = i">{{ t }}</button>
          </div>
        </div>
        <button class="primary" data-action="go:create" @click="go('create')"><ZIcon n="plus" />新建项目</button>
      </div>
      <p v-if="pending" role="status">正在读取作品…</p>
      <p v-else-if="error" role="alert">{{ error }}</p>
      <p v-else-if="!cards.length">暂无作品</p>
      <div v-else class="project-library-grid">
        <article v-for="c in cards" :key="c.id" class="music-card project-library-card">
          <div class="art"><ZProjectCover :project-id="c.id" :title="c.title" :has-cover="c.has_cover" /></div>
          <div class="info">
            <div class="project-card-heading">
              <h3>{{ c.title }}</h3>
              <p class="muted">{{ c.topic }}<template v-if="c.version_no"> · V{{ c.version_no }}</template></p>
            </div>
            <div class="stack project-card-actions">
              <ZProjectAudio v-if="c.status === 'finished'" :project-id="c.id" :version-id="c.head_version_id" :title="c.title" :has-midi="c.has_midi" />
              <div class="row"><button type="button" class="project-open" @click="selected = c.id">查看作品<ZIcon n="arrow" /></button></div>
            </div>
          </div>
        </article>
      </div>
      </section>
      <ZCreationTasks :projects="projects" @open="selected = $event" @completed="refreshProjects" />
    </div>
  </ZWorkbench>
</template>
