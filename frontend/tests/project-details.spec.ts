import { createApp, nextTick, type App } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ZProjectDetails from '../src/components/ZProjectDetails.vue'
import ZProjectAudio from '../src/components/ZProjectAudio.vue'
import type { Project } from '../src/types'
import type { CreationTask } from '../src/api/creationTasks'

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), poll: vi.fn() }))
vi.mock('../src/api/http', () => ({ http: { get: api.get, post: api.post } }))
vi.mock('../src/api/session', () => ({ onSessionReset: () => () => {} }))
vi.mock('../src/api/creationTasks', async importOriginal => ({
  ...await importOriginal<typeof import('../src/api/creationTasks')>(), pollCreation: api.poll,
}))

let app: App | undefined
let host: HTMLDivElement

function project(version = 4): Project {
  return {
    id: 'song', title: '村口那棵老树', topic: '思乡', status: 'finished', revision: version,
    version_no: version, head_version_id: 'v' + version, audio_url: '/audio',
    created_at: null, updated_at: null, synth: { audio_kind: 'vocal_mix' }, instruments: ['钢弦吉他', '刷子鼓'],
    lyrics: { sections: [{ type: '主歌', lines: ['版本' + version + '的歌词'] }] },
    versions: Array.from({ length: Math.max(4, version) }, (_, i) => ({
      id: 'v' + (i + 1), version_no: i + 1, parent_ids: [], change_note: '改稿' + (i + 1),
      qc_status: 'passed', is_current: i + 1 === version, created_at: null,
      instruments: i === 0 ? ['主旋律（尼龙吉他）', '和声（弦乐）'] : ['钢弦吉他', '刷子鼓'],
    })),
  }
}

function task(state: CreationTask['state'], version = 5): CreationTask {
  return {
    task_id: 'revision', task_type: 'revise', project_id: 'song', state,
    stage: state === 'SUCCEEDED' ? 'COMPLETED' : 'RENDERING_VOCALS',
    progress: state === 'SUCCEEDED' ? 100 : 65, error: null,
    result: state === 'SUCCEEDED' ? { project_id: 'song', version_id: 'v' + version } : {},
    elapsed_seconds: null,
  }
}

function mount(component: typeof ZProjectDetails | typeof ZProjectAudio, props: Record<string, unknown>) {
  app = createApp(component, props)
  app.mount(host)
}

beforeEach(() => {
  vi.resetAllMocks()
  host = document.createElement('div')
  document.body.append(host)
})

afterEach(() => {
  app?.unmount()
  app = undefined
  host.remove()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('作品详情的改稿恢复', () => {
  it('从器乐版本提交演唱问题时明确请求演唱生成', async () => {
    const instrumental = { ...project(1), synth: { audio_kind: 'instrumental_demo' } }
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [] } } : { data: { project: instrumental } })
    api.post.mockResolvedValue({ data: { ...task('FAILED'), error: 'engine unavailable' } })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.querySelector('#work-instruction')?.hasAttribute('disabled')).toBe(false))
    const instruction = host.querySelector('#work-instruction') as HTMLTextAreaElement
    instruction.value = '节奏还是太快；出现多人演唱并且杂音，声音不干净'
    instruction.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    Array.from(host.querySelectorAll('button')).find(button => button.textContent === '生成修改版本')!.click()
    await vi.waitFor(() => expect(api.post).toHaveBeenCalledWith('/creation-tasks/projects/song/revise',
      expect.objectContaining({ vocal: true, base_version_id: 'v1' }), expect.any(Object)))
  })

  it('重新进入后接续任务，完成时显示 V5 和对应歌词', async () => {
    let saved = project()
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [task('RUNNING')] } } : { data: { project: saved } })
    api.poll.mockImplementation(async (_id, _signal, progress) => {
      saved = project(5)
      const finished = task('SUCCEEDED')
      progress(finished)
      return finished
    })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.querySelector('h3')?.textContent).toContain('V5'))
    expect(api.get).toHaveBeenCalledWith('/creation-tasks', expect.objectContaining({ params: { project_id: 'song' } }))
    expect(api.poll).toHaveBeenCalledWith('revision', expect.any(AbortSignal), expect.any(Function))
    expect((host.querySelector('#work-lyrics') as HTMLTextAreaElement).value).toContain('版本5的歌词')
    expect(host.querySelectorAll('.project-version-row')).toHaveLength(5)
    expect(host.querySelector('.project-record-info .project-instruments')?.textContent).toContain('钢弦吉他')
    expect(host.querySelector('.project-version-row .project-instruments')?.textContent).toContain('和声（弦乐）')
    expect(api.post).not.toHaveBeenCalled()
  })

  it('保留已激活的旧版本，不因历史成功任务切回 V4', async () => {
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [task('SUCCEEDED', 4)] } } : { data: { project: project(1) } })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.textContent).toContain('创作完成'))
    expect(host.querySelector('h3')?.textContent).toContain('V1')
    expect(api.poll).not.toHaveBeenCalled()
    const switchButton = Array.from(host.querySelectorAll('button')).find(button => button.textContent === '切换到 V4')!
    switchButton.click()
    await vi.waitFor(() => expect(api.post).toHaveBeenCalledWith('/projects/song/versions/v4/activate', null, expect.any(Object)))
  })

  it('任务失败时显示真实原因并保留已保存的版本', async () => {
    const failed = { ...task('FAILED'), error: '演唱咬字或歌词顺序未通过校验' }
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [failed] } } : { data: { project: project() } })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.querySelector('[role=alert]')?.textContent).toContain(failed.error))
    expect(host.querySelectorAll('.project-version-row')).toHaveLength(4)
    expect(api.post).not.toHaveBeenCalled()
  })

  it('100% 但结果版本不存在时明确报错，并保留改稿要求', async () => {
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [task('SUCCEEDED', 4)] } } : { data: { project: project() } })
    api.post.mockResolvedValue({ data: task('SUCCEEDED', 5) })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.textContent).toContain('创作完成'))
    const instruction = host.querySelector('#work-instruction') as HTMLTextAreaElement
    instruction.value = '不要杂音，不要出现一首歌三个声音唱，节奏还是太快'
    instruction.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    Array.from(host.querySelectorAll('button')).find(button => button.textContent === '生成修改版本')!.click()
    await vi.waitFor(() => expect(host.querySelector('[role=alert]')?.textContent).toContain('未读取到对应的新版本'))
    expect(api.post).toHaveBeenCalledWith('/creation-tasks/projects/song/revise', expect.objectContaining({ vocal: true }), expect.any(Object))
    expect(instruction.value).toContain('不要杂音')
    expect(host.querySelector('h3')?.textContent).toContain('V4')
    expect(host.querySelector('.project-versions [role=status]')?.textContent).not.toContain('100%')
  })

  it('新提交尚未返回时清除上次任务的 100%', async () => {
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [task('SUCCEEDED', 4)] } } : { data: { project: project() } })
    api.post.mockImplementation(() => new Promise(() => {}))
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.textContent).toContain('100%'))
    const instruction = host.querySelector('#work-instruction') as HTMLTextAreaElement
    instruction.value = '不要杂音'
    instruction.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    Array.from(host.querySelectorAll('button')).find(button => button.textContent === '生成修改版本')!.click()
    await nextTick()
    expect(host.querySelector('.project-versions [role=status]')).toBeNull()
  })

  it('提交改稿却返回原版本时不清空改稿要求', async () => {
    api.get.mockImplementation(async (url: string) => url === '/creation-tasks'
      ? { data: { tasks: [] } } : { data: { project: project() } })
    api.post.mockResolvedValue({ data: task('SUCCEEDED', 4) })
    mount(ZProjectDetails, { projectId: 'song' })
    await vi.waitFor(() => expect(host.querySelector('#work-instruction')?.hasAttribute('disabled')).toBe(false))
    const instruction = host.querySelector('#work-instruction') as HTMLTextAreaElement
    instruction.value = '不要杂音'
    instruction.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    Array.from(host.querySelectorAll('button')).find(button => button.textContent === '生成修改版本')!.click()
    await vi.waitFor(() => expect(host.querySelector('[role=alert]')?.textContent).toContain('返回了原版本'))
    expect(instruction.value).toBe('不要杂音')
  })
})

describe('唱片卡片播放', () => {
  it('使用当前版本音频，支持播放、暂停和拖动进度', async () => {
    const createUrl = vi.fn(() => 'blob:preview')
    const revokeUrl = vi.fn()
    vi.stubGlobal('URL', class extends URL { static createObjectURL = createUrl; static revokeObjectURL = revokeUrl })
    const play = vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(function (this: HTMLMediaElement) {
      this.dispatchEvent(new Event('play'))
      return Promise.resolve()
    })
    const pause = vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(function (this: HTMLMediaElement) {
      this.dispatchEvent(new Event('pause'))
    })
    api.get.mockResolvedValue({ data: new Blob(['audio'], { type: 'audio/wav' }) })
    mount(ZProjectAudio, { projectId: 'song', versionId: 'v4', title: '村口那棵老树', presentation: 'record' })
    ;(host.querySelector('button[aria-label="加载试听"]') as HTMLButtonElement).click()
    await vi.waitFor(() => expect(play).toHaveBeenCalled())
    expect(api.get).toHaveBeenCalledWith('/projects/song/audio', expect.objectContaining({ params: { version_id: 'v4' } }))
    expect(host.querySelector('.z-vinyl-big')?.classList.contains('spinning')).toBe(true)
    const audio = host.querySelector('audio')!
    Object.defineProperty(audio, 'duration', { value: 120, configurable: true })
    Object.defineProperty(audio, 'paused', { value: false, configurable: true })
    audio.dispatchEvent(new Event('loadedmetadata'))
    await nextTick()
    const seek = host.querySelector('input[type=range]') as HTMLInputElement
    seek.value = '45'
    seek.dispatchEvent(new Event('input', { bubbles: true }))
    expect(audio.currentTime).toBe(45)
    ;(host.querySelector('button[aria-label="暂停"]') as HTMLButtonElement).click()
    await nextTick()
    expect(pause).toHaveBeenCalled()
    expect(host.querySelector('.z-vinyl-big')?.classList.contains('spinning')).toBe(false)
    expect(host.querySelector('a[download]')?.getAttribute('href')).toBe('blob:preview')
    app?.unmount()
    app = undefined
    expect(revokeUrl).toHaveBeenCalledWith('blob:preview')
  })
})
