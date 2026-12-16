<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { http } from '../api/http'
import { onSessionReset } from '../api/session'
import { taskActive, taskLabel, type CreationTask } from '../api/creationTasks'
import type { Project } from '../types'

const props = defineProps<{ projects?: Project[] }>()
const projectNames = computed(() => new Map((props.projects ?? []).map(project => [project.id, project.title])))
const emit = defineEmits<{ open: [id: string]; completed: [] }>()
const tasks = ref<CreationTask[]>([])
const error = ref('')
const busy = ref('')
const controller = new AbortController()
let timer: number | undefined
let loaded = false

async function refresh() {
  window.clearTimeout(timer)
  if (controller.signal.aborted) return
  try {
    const { data } = await http.get<{ tasks: CreationTask[] }>('/creation-tasks', { signal: controller.signal })
    const succeeded = new Set(tasks.value.filter(task => task.state === 'SUCCEEDED').map(task => task.task_id))
    if (loaded && data.tasks.some(task => task.state === 'SUCCEEDED' && !succeeded.has(task.task_id))) {
      emit('completed')
    }
    loaded = true
    tasks.value = data.tasks
    error.value = ''
  } catch (reason) {
    if (!controller.signal.aborted) error.value = (reason as Error).message
  } finally {
    if (!controller.signal.aborted) timer = window.setTimeout(refresh, tasks.value.some(taskActive) ? 1500 : 5000)
  }
}

async function change(task: CreationTask, action: 'cancel' | 'retry') {
  if (busy.value) return
  busy.value = task.task_id
  try {
    await http.post('/creation-tasks/' + task.task_id + '/' + action, null, { signal: controller.signal })
    await refresh()
  } catch (reason) {
    if (!controller.signal.aborted) error.value = (reason as Error).message
  } finally { busy.value = '' }
}

function cleanup() {
  window.clearTimeout(timer)
  controller.abort()
  tasks.value = []
}
const stop = onSessionReset(cleanup)
onMounted(refresh)
onUnmounted(() => { stop(); cleanup() })
</script>

<template>
  <section v-if="tasks.length || error" class="panel creation-tasks" aria-label="创作任务">
    <h3>创作任务</h3>
    <p v-if="error" role="alert">{{ error }} <button type="button" @click="refresh">重新读取</button></p>
    <div v-if="tasks.length" class="creation-task-list" role="table" aria-label="创作任务列表">
      <div class="creation-task-columns" role="row">
        <span role="columnheader">作品</span><span role="columnheader">状态</span>
        <span role="columnheader">进度</span><span role="columnheader">操作</span>
      </div>
      <div v-for="task in tasks" :key="task.task_id" class="creation-task-row" :class="'task-' + task.state.toLowerCase()" role="row">
        <div class="creation-task-info" role="cell">
          <strong>{{ projectNames.get(task.project_id || '') || (task.task_type === 'revise' ? '作品改稿' : '音乐创作') }}</strong>
          <span v-if="projectNames.has(task.project_id || '')" class="muted">{{ task.task_type === 'revise' ? '作品改稿' : '音乐创作' }}</span>
          <p v-if="task.error" class="muted creation-task-error">{{ task.error }}</p>
        </div>
        <div role="cell"><span class="creation-task-state">{{ taskLabel(task) }}</span></div>
        <div class="creation-task-progress" role="cell">
          <div class="bar" role="progressbar" aria-label="创作进度" :aria-valuenow="task.progress" aria-valuemin="0" aria-valuemax="100"><i :style="{ width: task.progress + '%' }"></i></div>
          <span>{{ task.progress }}%</span>
        </div>
        <div class="creation-task-action" role="cell">
          <button v-if="taskActive(task)" type="button" :disabled="!!busy" @click="change(task, 'cancel')">取消</button>
          <button v-else-if="task.state === 'FAILED' || task.state === 'CANCELED'" type="button" :disabled="!!busy" @click="change(task, 'retry')">重试</button>
          <button v-else-if="task.project_id" type="button" @click="$emit('open', task.project_id)">打开作品</button>
        </div>
      </div>
    </div>
  </section>
</template>
