import { http } from './http'

export interface CreationTask {
  task_id: string
  task_type: 'compose' | 'revise'
  state: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELED'
  stage: string | null
  progress: number
  error: string | null
  project_id: string | null
  result: { project_id?: string; version_id?: string }
  elapsed_seconds: number | null
}

const labels: Record<string, string> = {
  PREPARING: '准备创作', GENERATING_LYRICS: '整理作曲方案与歌词', BUILDING_SCORE: '生成曲谱',
  RENDERING_AUDIO: '渲染音频', RENDERING_VOCALS: '合成歌声与伴奏', CHECKING_VOCALS: '逐句校验歌词和咬字',
  RETRYING_VOCALS: '重新合成演唱', SAVING_ASSETS: '保存作品', COMPLETED: '创作完成',
}
export function taskLabel(task: CreationTask) {
  if (task.state === 'QUEUED') return '等待创作 Worker'
  if (task.state === 'FAILED') return '创作失败'
  if (task.state === 'CANCELED') return '已取消'
  return labels[task.stage || ''] || task.state
}

export function taskActive(task: CreationTask) { return task.state === 'QUEUED' || task.state === 'RUNNING' }

export async function pollCreation(id: string, signal: AbortSignal, onProgress: (task: CreationTask) => void) {
  while (!signal.aborted) {
    const { data } = await http.get<CreationTask>('/creation-tasks/' + id, { signal })
    if (signal.aborted) return
    onProgress(data)
    if (!taskActive(data)) return data
    await new Promise<void>(resolve => {
      const done = () => {
        window.clearTimeout(timer)
        signal.removeEventListener('abort', done)
        resolve()
      }
      const timer = window.setTimeout(done, 900)
      signal.addEventListener('abort', done, { once: true })
    })
  }
}
