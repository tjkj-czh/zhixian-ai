import { reactive, ref } from 'vue'
import { onSessionReset } from '../api/session'

/**
 * 目录与共享业务状态（原引擎模块级变量的响应式化）。
 * 数据值与原型逐字一致（P0-00：示例数据属于既有页面内容，锁定不动）。
 */
export const tracks = ['山河远歌', '故乡月', '江上听风', '战鼓长歌', '村口的老树', '星河来信']
export const genres = ['国风 · 史诗', '民谣 · 思乡', '新中式 · 抒情', '史诗 · 激昂', '民谣 · 温暖', '流行 · 治愈']
export const lengths = ['04:32', '04:08', '03:56', '04:41', '03:40', '03:59']
export const albumOf = (s: number) => [0, 2, 1, 4, 5, 3][((s % 6) + 6) % 6]

export const ZX_ALIAS: Record<string, string> = {
  community: 'discover',
  'voice-lab': 'voice',
  ziqi: 'create',
  works: 'projects',
  'my-music': 'library',
  account: 'profile',
}

/** 页面标题（含 v2 追加项），与原型 names 一致 */
export const PAGES: Record<string, string> = {
  home: '首页', voice: '声音实验室', test: '音域测试', report: '声音分析报告',
  recommend: '寻音 · 歌曲推荐', create: '子期 · AI 创作', plan: '创作方案',
  lyrics: 'AI 作词', compose: 'AI 作曲', arrange: '智能编曲', sing: 'AI 演唱',
  studio: '音乐工作站', projects: '我的作品', discover: '作品广场', library: '音乐库',
  playlist: '我的歌单', player: '音乐播放', search: '搜索结果', member: '会员中心',
  profile: '个人中心', admin: '运营总览', users: '用户管理', models: '模型管理',
  agents: '智能体管理', tasks: '任务监控', gpu: 'GPU 资源', rights: '授权管理',
  billing: '财务与成本', sys: '系统设置', 'home-compact': '精简首页',
  'create-chat': '子期创作对话', explore: '音乐发现', landing: '品牌首页',
  favorites: '我的收藏', albums: '我的专辑', history: '最近播放',
  'player-night': '沉浸式播放器',
}

export const ADMIN_PAGES = ['admin', 'users', 'models', 'agents', 'tasks', 'gpu', 'rights', 'billing', 'sys']

export const voiceRoutes = ['voice', 'test', 'report', 'recommend']
export const createRoutes = ['create', 'create-chat', 'plan', 'lyrics', 'compose', 'arrange', 'sing']
export const activeNavOf = (page: string) =>
  voiceRoutes.includes(page) ? 'voice'
    : createRoutes.includes(page) ? 'create'
      : page.startsWith('player') || ['favorites', 'albums', 'history', 'playlist'].includes(page) ? 'library'
        : ['home-compact', 'explore', 'landing'].includes(page) ? 'home'
          : page

/** 卡片点进播放页时携带的真实曲目标识（原型 np 变量） */
export const np = ref<{ t: string; art: string; len: string } | null>(null)

/** 收藏集合（原型 liked Set） */
export const liked = ref(new Set<number>())

/** 搜索关键词（原型 search） */
export const searchText = ref('')

/** 创作表单状态（原型 state 对象，值逐字一致） */
const createDefaults = {
  theme: '思乡',
  style: '国风民谣',
  story: '我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。',
  key: 'G 大调',
  bpm: 76,
  mode: '智能创作',
  voice: 'AI 歌手',
  tempo: '',
  mood: '',
}
export const createForm = reactive({ ...createDefaults })

/** 歌词编辑器内容（原型 lyrics） */
const defaultLyrics = '[主歌 A]\n路过岁月长长的站台\n又想起那棵老槐树\n村口的老路还在不在\n是否依旧等我回来\n\n[副歌]\n家乡的风，吹在心上\n我多想再听父母的叮咛\n一盏灯火，照亮归途\n山水依旧，等我回家。'
export const lyrics = ref(defaultLyrics)

/** 子期对话消息（原型 chatMessages 数组） */
export const chatMessages = ref<string[]>([])

export function resetCatalog() {
  np.value = null
  liked.value = new Set()
  searchText.value = ''
  Object.assign(createForm, createDefaults)
  lyrics.value = defaultLyrics
  chatMessages.value = []
}
onSessionReset(resetCatalog)
