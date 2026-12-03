/**
 * 交互动作（原引擎 data-action 分发的 Vue 等价实现，提示文案逐字一致）。
 */
import { tracks, lengths, np, liked, searchText } from '../stores/catalog'
import { song } from '../stores/player'
import { toast, dialog, zBtn } from '../stores/ui'

/** 原型 song: 动作 */
export function playSong(i: number, meta?: { title?: string; art?: string; len?: string }) {
  song.value = i
  np.value = meta?.title
    ? { t: meta.title, art: meta.art || '', len: meta.len || lengths[i] }
    : null
  location.hash = 'player'
  toast((np.value ? np.value.t : tracks[song.value]) + ' · 示例曲目，真实音源待接入。')
}

/** 原型 like: 动作 */
export function toggleLike(i: number) {
  if (liked.value.has(i)) liked.value.delete(i)
  else liked.value.add(i)
  liked.value = new Set(liked.value) // 触发响应式更新
  toast(liked.value.has(i) ? '已加入收藏' : '已取消收藏')
}

/** 原型 vtab: 动作（兄弟按钮 on 类切换 + 提示） */
export function vtabClick(e: MouseEvent, group: string) {
  const el = e.currentTarget as HTMLElement
  const list = el.closest('.z-tabs,.z-discover-cats,.z-themegrid')
  if (list) {
    list.querySelectorAll('button').forEach((x) => x.classList.remove('on'))
    el.classList.add('on')
  }
  if (group === 'librarynav') {
    location.hash = ['library', 'favorites', 'playlist', 'albums', 'projects'][Number(el.dataset.idx)]
  } else if (['rank', 'recommend', 'discover', 'type', 'themefilter', 'sort', 'listview', 'searchkind', 'lyrics', 'related'].includes(group)) {
    toast('已切换 ' + el.textContent?.trim() + ' · 本地示例')
  }
}

/** 原型 vlyric: 动作 */
export function vlyricClick(e: MouseEvent) {
  const el = e.currentTarget as HTMLElement
  el.parentElement!.querySelectorAll('button').forEach((x) => x.classList.remove('on'))
  el.classList.add('on')
}

/** 原型 vrefresh: 动作（轮换第一张卡片） */
export function vrefreshClick() {
  const g = document.querySelector('.z-home-left .z-cards')
  if (g && g.firstElementChild) g.append(g.firstElementChild)
}

const DEMO_TOASTS: Record<string, string> = {
  export: '真实音频导出需要音乐引擎；可在工作站导出配置 JSON。',
  'ai-demo': '已记录界面操作；实际 AI 模型尚未接入。',
  'member-demo': '正式套餐与权益待运营确认。',
  'profile-demo': '账号服务尚未接入。',
}
export function demoToast(action: string) {
  toast(DEMO_TOASTS[action] || '此操作为原型展示。')
}

/** 原型 intro: 动作 */
export function openIntro() {
  dialog('欢迎来到知弦', '<p>从声音测试到故事灵感、创作方案、作词、作曲、编曲、演唱和多轨制作。</p><br>' + zBtn('体验创作流程', 'intro-start', 'arrow', 'primary'))
}

/** 搜索提交（原型 v2search 表单） */
export function submitSearch(value: string) {
  searchText.value = value.trim()
  location.hash = 'search'
}
