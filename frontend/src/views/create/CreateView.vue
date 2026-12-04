<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { clearHandoff, loadHandoff } from '../../stores/creationHandoff'
import type { CreationHandoff } from '../../types'
import ZIcon from '../../components/ZIcon.vue'
import ZField from '../../components/ZField.vue'
import { createForm } from '../../stores/catalog'

/** AI 创作工坊（引擎 v2create() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const STEPS: Array<[string, string, string]> = [
  ['pen', '创作主题', '选择题材与风格'],
  ['list', '灵感描述', '输入故事或关键词'],
  ['mic', '声音设置', '使用你的声音或AI歌手'],
  ['music', '生成歌曲', '获得完整作品'],
]
const THEMES = ['爱情', '思乡', '风景', '战争', '励志', '赞美', '自定义']

const styles = ['国风民谣', '国风 · 抒情', '流行', '民谣', '史诗交响', '摇滚', 'R&B', '纯音乐']
const tempos = ['中速 (70–90 BPM)', '慢速 (50–70 BPM)', '快速 (100–140 BPM)']
const handoff = ref<CreationHandoff | null>(null)
const handoffError = ref('')
const controller = new AbortController()
let original: Pick<typeof createForm, 'theme' | 'style' | 'bpm' | 'tempo' | 'key'> | undefined
const themes = computed(() => [...new Set([...THEMES, ...(handoff.value ? [handoff.value.topic] : [])])])
const styleOptions = computed(() => [...new Set([...styles, ...(handoff.value ? [handoff.value.recommended_style] : [])])])
const tempoOptions = computed(() => handoff.value ? [handoff.value.bpm + ' BPM', ...tempos] : tempos)

onMounted(async () => {
  try {
    const data = await loadHandoff(controller.signal)
    if (!data) return
    const { theme, style, bpm, tempo, key } = createForm
    original = { theme, style, bpm, tempo, key }
    handoff.value = data
    Object.assign(createForm, {
      theme: data.topic, style: data.recommended_style, bpm: data.bpm, tempo: data.bpm + ' BPM',
      key: data.key + (data.mode === 'major' ? ' 大调' : ' 小调'),
    })
  } catch (error) {
    handoffError.value = (error as Error).message
  }
})
onUnmounted(() => controller.abort())
function removeHandoff() {
  clearHandoff()
  handoff.value = null
  if (original) Object.assign(createForm, original)
}

function go(to: string) { location.hash = to }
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
        <h3>灵感描述 <em>必填</em></h3>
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
        <ZField label="情感基调" name="mood" :vals="['温暖 · 怀念', '深情 · 浪漫', '悲壮 · 激昂', '宁静 · 治愈', '欢乐 · 轻快']" />
        <ZField label="歌曲节奏" name="tempo" :vals="tempoOptions" />
        <ZField label="演唱方式" name="voice" :vals="['AI 歌手', '本人录唱', '授权音库']" />
        <ZField label="创作模式" name="mode" :vals="['智能创作', '专业创作', '本地创作']" />
        <div class="z-create-buttons">
          <button class="z-teal" data-action="go:plan" @click="go('plan')"><ZIcon n="music" />开始生成歌曲</button>
          <button class="z-outline" data-action="go:create-chat" @click="go('create-chat')"><ZIcon n="spark" />与子期对话</button>
        </div>
        <small>原型预览：生成能力待接入音乐模型。</small>
      </div>
    </section>
  </div>
</template>
