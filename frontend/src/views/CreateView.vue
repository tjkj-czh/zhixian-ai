<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useStore, type Project } from '../stores'
import { api } from '../api'
import ZxIcon from '../components/common/ZxIcon.vue'

const router = useRouter()
const store = useStore()

const TOPICS = ['爱情', '思乡', '风景', '战争', '励志', '赞美', '自定义']
const topic = ref('风景')
const clues = ref('')
const style = ref('')
const bpm = ref<number | null>(null)
const route = ref('fast')
const profileId = ref<string | null>(null)
const recommendation = ref<any>(null)
const busyRec = ref(false)
const busyCompose = ref(false)
const error = ref('')
const result = ref<Project | null>(null)
const revision = ref('')
const busyRevise = ref(false)
const versions = ref<any[]>([])

const mood = ref('温暖 · 怀念')
const tempo = ref('中速 50-90 BPM')
const singMode = ref('使用我的声音')

const steps = [
  { icon: 'pen', title: '创作主题', sub: '选择题材与风格' },
  { icon: 'edit', title: '灵感描述', sub: '输入故事与关键词' },
  { icon: 'mic', title: '声音设置', sub: '使用你的声音或 AI 歌手' },
  { icon: 'wave', title: '生成歌曲', sub: '选定创作方向' },
]

const MOODS = ['温暖 · 怀念', '悲壮 · 激昂', '清冷 · 孤远', '明亮 · 治愈', '热烈 · 笃定']
const TEMPOS = [
  { label: '慢速 50-70 BPM', bpm: 64 },
  { label: '中速 50-90 BPM', bpm: 76 },
  { label: '中快 90-120 BPM', bpm: 104 },
  { label: '快速 120-160 BPM', bpm: 136 },
]
const SING_MODES = ['使用我的声音', 'AI 女声', 'AI 男声', '纯音乐']

const canCompose = computed(() => !!clues.value.trim())
const maxLen = 500

onMounted(() => {
  profileId.value = store.activeProfile?.id || null
  store.fetchProjects().catch(() => {})
})

function onTempo(v: string) {
  tempo.value = v
  const t = TEMPOS.find((x) => x.label === v)
  if (t) bpm.value = t.bpm
}

async function doRecommend() {
  if (!profileId.value) { router.push('/voice-lab'); return }
  busyRec.value = true
  try {
    const res: any = await api.recommend(profileId.value, topic.value)
    recommendation.value = res
    if (!style.value) style.value = res.recommendations[0]?.style || ''
    if (!bpm.value) bpm.value = res.recommendations[0]?.bpm || null
  } catch (e: any) { error.value = e.message } finally { busyRec.value = false }
}

async function compose() {
  if (!canCompose.value) { error.value = '请填写灵感描述'; return }
  busyCompose.value = true; error.value = ''
  try {
    const res: any = await api.compose({
      topic: topic.value === '自定义' ? '其他' : topic.value,
      clues: clues.value,
      style: style.value || undefined,
      bpm: bpm.value || undefined,
      route: route.value,
      voice_profile_id: profileId.value || undefined,
    })
    result.value = res
    store.currentProject = res
    const detail: any = await api.getProject(res.id)
    versions.value = detail.project.versions || []
    store.fetchProjects().catch(() => {})
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e: any) { error.value = e.message } finally { busyCompose.value = false }
}

async function revise() {
  if (!result.value || !revision.value.trim()) return
  busyRevise.value = true; error.value = ''
  try {
    const res: any = await api.revise(result.value.id, revision.value)
    result.value = res
    const detail: any = await api.getProject(res.id)
    versions.value = detail.project.versions || []
    revision.value = ''
    store.fetchProjects().catch(() => {})
  } catch (e: any) { error.value = e.message } finally { busyRevise.value = false }
}

async function activate(vid: string) {
  if (!result.value) return
  try {
    await api.activateVersion(result.value.id, vid)
    const detail: any = await api.getProject(result.value.id)
    result.value = detail.project
    versions.value = detail.project.versions || []
  } catch (e: any) { error.value = e.message }
}

function play() {
  if (result.value) {
    store.playTrack({
      id: result.value.id,
      title: result.value.title,
      subtitle: `${result.value.topic} · 知弦AI`,
      cover: '/assets/album-shanhe.png',
      url: result.value.audio_url,
    })
    router.push('/player')
  }
}
</script>

<template>
  <div class="cv">
    <!-- 山水横幅 -->
    <header class="cv-banner">
      <div class="cv-banner-bg" />
      <div class="cv-banner-shade" />
      <div class="cv-banner-txt">
        <h1>AI 创作工坊</h1>
        <p>你的灵感，我们为你谱成歌</p>
      </div>
    </header>

    <!-- 四步流程 -->
    <div class="steps">
      <div v-for="(s, i) in steps" :key="s.title" class="step">
        <div class="step-node">
          <ZxIcon :name="s.icon" :size="15" />
        </div>
        <div class="step-txt">
          <b>{{ s.title }}</b>
          <span>{{ s.sub }}</span>
        </div>
        <div v-if="i < steps.length - 1" class="step-line" />
      </div>
    </div>

    <!-- 表单 -->
    <section class="cv-card">
      <div class="cv-left">
        <div class="f-label">创作主题 <b>*</b></div>
        <div class="topic-tags">
          <button
            v-for="t in TOPICS" :key="t"
            class="topic-tag" :class="{ on: topic === t }"
            @click="topic = t"
          >{{ t }}</button>
        </div>

        <div class="f-label" style="margin-top:16px">灵感描述 <b>*</b></div>
        <div class="ta-wrap">
          <textarea
            v-model="clues" class="cv-ta" :maxlength="maxLen" rows="6"
            placeholder="我想写一首关于思乡的歌，讲述多年在外的游子，对家乡、父母和童年老树的怀念，整体温暖而略带感伤。"
          />
          <span class="ta-count">{{ clues.length }}/{{ maxLen }}</span>
        </div>
      </div>

      <div class="cv-right">
        <label class="f-field">
          <span class="f-label">音乐风格</span>
          <select v-model="style" class="f-select">
            <option value="">自动匹配（推荐）</option>
            <option>国风 · 抒情</option>
            <option>古风 · 叙事</option>
            <option>新中式 · 抒情</option>
            <option>民谣</option>
            <option>流行</option>
            <option>史诗交响</option>
          </select>
        </label>

        <label class="f-field">
          <span class="f-label">情感基调</span>
          <select v-model="mood" class="f-select">
            <option v-for="m in MOODS" :key="m">{{ m }}</option>
          </select>
        </label>

        <label class="f-field">
          <span class="f-label">曲调节奏</span>
          <select :value="tempo" class="f-select" @change="onTempo(($event.target as HTMLSelectElement).value)">
            <option v-for="t in TEMPOS" :key="t.label" :value="t.label">{{ t.label }}</option>
          </select>
        </label>

        <label class="f-field">
          <span class="f-label">演唱方式</span>
          <select v-model="singMode" class="f-select">
            <option v-for="s in SING_MODES" :key="s">{{ s }}</option>
          </select>
        </label>

        <div class="f-field">
          <span class="f-label">声音画像</span>
          <select v-model="profileId" class="f-select">
            <option :value="null">不使用（通用创作）</option>
            <option v-for="p in store.profiles" :key="p.id" :value="p.id">{{ p.name }} · {{ p.voice_type }}</option>
          </select>
          <div class="f-hint">
            <button class="link-btn" @click="doRecommend">
              <span v-if="busyRec" class="zx-spinner" /> 智能推荐曲风
            </button>
          </div>
        </div>

        <div class="f-field">
          <span class="f-label">创作路线</span>
          <div class="route-row">
            <button class="route-btn" :class="{ on: route === 'fast' }" @click="route = 'fast'">快速整曲</button>
            <button class="route-btn" :class="{ on: route === 'professional' }" @click="route = 'professional'">专业曲谱</button>
          </div>
        </div>
      </div>
    </section>

    <div v-if="recommendation" class="rec-tip">
      声线 {{ recommendation.voice_summary?.voice_type }} · 推荐
      <b v-for="(r, i) in recommendation.recommendations" :key="i">{{ i > 0 ? ' / ' : '' }}{{ r.style }}</b>
      · 建议调性 {{ recommendation.key_suggestion?.key }}
      <span class="rec-advice">{{ recommendation.advice }}</span>
    </div>
    <div v-if="error" class="zx-alert error">{{ error }}</div>

    <div class="cv-submit">
      <button class="cv-go" :disabled="busyCompose || !canCompose" @click="compose">
        <span v-if="busyCompose" class="zx-spinner" />
        <ZxIcon v-else name="music" :size="15" />
        {{ busyCompose ? 'AI 正在作词作曲编曲…' : '开始生成歌曲' }}
      </button>
      <p class="cv-go-hint">约 30-60 秒完成，生成后可在工作站精细修改</p>
    </div>

    <!-- 生成结果 -->
    <section v-if="result" class="result">
      <div class="res-head">
        <div>
          <h2>{{ result.title }} <span class="zx-seal">曲</span></h2>
          <p>
            {{ result.topic }} · {{ result.spec?.genre || '国风' }} · {{ result.spec?.key || '—' }} 调 ·
            引擎 {{ result.engine === 'llm' ? 'AI 大模型' : '内置模板' }}
          </p>
        </div>
        <div class="res-actions">
          <button class="zx-btn zx-btn-primary zx-btn-sm" @click="play"><ZxIcon name="play" :size="11" /> 播放成品</button>
          <button class="zx-btn zx-btn-sm" @click="router.push('/studio')">工作站</button>
        </div>
      </div>

      <div class="zx-sec">
        <span class="zx-sec-title"><ZxIcon name="doc" :size="15" class="ico" />歌词</span>
        <div class="grow" />
        <span v-if="versions.length" class="zx-sec-count">共 {{ versions.length }} 个版本</span>
      </div>
      <div class="lyrics">
        <div v-for="(sec, si) in result.lyrics?.sections || []" :key="si" class="lyric-block">
          <h4>{{ sec.type }}</h4>
          <div v-for="(line, li) in sec.lines" :key="li" class="lyric-line">{{ line }}</div>
        </div>
      </div>

      <div class="zx-sec">
        <span class="zx-sec-title"><ZxIcon name="edit" :size="15" class="ico" />修改迭代</span>
      </div>
      <p class="revise-sub">告诉 AI 想怎么改，例如「副歌再激昂些」「把桥段的雨改成雪」。</p>
      <div class="revise-row">
        <input v-model="revision" class="f-input" placeholder="输入修改要求…" @keyup.enter="revise" />
        <button class="zx-btn zx-btn-primary" :disabled="busyRevise || !revision.trim()" @click="revise">
          <span v-if="busyRevise" class="zx-spinner" /> 生成新版本
        </button>
      </div>
      <div v-if="versions.length" class="versions">
        <button
          v-for="v in versions" :key="v.id"
          class="ver-chip" :class="{ on: v.is_current }"
          :disabled="v.is_current"
          @click="activate(v.id)"
        >V{{ v.version_no }} {{ v.is_current ? '· 当前' : '' }}</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.cv { max-width: 1180px; }

/* 横幅 */
.cv-banner {
  position: relative; height: 116px; border-radius: 12px; overflow: hidden;
  border: 1px solid var(--zx-line); box-shadow: var(--zx-shadow-sm);
}
.cv-banner-bg {
  position: absolute; inset: 0;
  background: url('/assets/banner-landscape.png') right center / cover no-repeat;
}
.cv-banner-shade {
  position: absolute; inset: 0;
  background: linear-gradient(95deg, rgba(250, 253, 251, .95) 0%, rgba(246, 251, 248, .8) 40%, rgba(240, 248, 245, .2) 70%, transparent 100%);
}
.cv-banner-txt { position: relative; z-index: 2; padding: 22px 32px; }
.cv-banner-txt h1 {
  font-family: var(--zx-serif); font-size: 26px; color: var(--zx-ink);
  letter-spacing: 2px; font-weight: 700;
}
.cv-banner-txt p { font-size: 12.5px; color: var(--zx-ink-3); margin-top: 7px; }

/* 四步 */
.steps {
  display: grid; grid-template-columns: repeat(4, 1fr);
  margin: 12px 0; padding: 12px 8px;
  background: #fff; border: 1px solid var(--zx-line); border-radius: 10px;
}
.step { position: relative; display: flex; align-items: center; gap: 9px; padding: 0 14px; }
.step-node {
  width: 30px; height: 30px; border-radius: 50%; flex: none;
  display: grid; place-items: center; color: var(--zx-jade);
  background: var(--zx-jade-pale); border: 1px solid rgba(21, 124, 136, .22);
}
.step-txt { min-width: 0; }
.step-txt b { display: block; font-size: 12.5px; color: var(--zx-ink); font-weight: 600; }
.step-txt span { display: block; font-size: 10.5px; color: var(--zx-ink-3); margin-top: 2px; }
.step-line {
  position: absolute; right: 4px; top: 50%; width: 14px; height: 1px;
  background: linear-gradient(90deg, var(--zx-line), transparent);
}

/* 表单卡 */
.cv-card {
  display: grid; grid-template-columns: 1.35fr 1fr; gap: 30px; align-items: stretch;
  background: #fff; border: 1px solid var(--zx-line); border-radius: 12px;
  padding: 20px 22px; box-shadow: var(--zx-shadow-sm);
}
.cv-left { display: flex; flex-direction: column; }
.f-label { display: block; font-size: 12px; color: var(--zx-ink-2); font-weight: 600; margin-bottom: 8px; }
.f-label b { color: var(--zx-cinnabar); }
.topic-tags { display: flex; flex-wrap: wrap; gap: 7px; }
.topic-tag {
  padding: 5px 15px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--zx-line); background: #fff;
  font-size: 12px; color: var(--zx-ink-2); transition: .15s;
}
.topic-tag:hover { border-color: var(--zx-jade); color: var(--zx-jade); }
.topic-tag.on {
  background: linear-gradient(135deg, #17808C, #0E6470); border-color: transparent;
  color: #fff; box-shadow: 0 3px 10px rgba(21, 124, 136, .26);
}
.ta-wrap { position: relative; flex: 1; display: flex; flex-direction: column; }
.cv-ta {
  width: 100%; flex: 1; min-height: 178px; border: 1px solid var(--zx-line); border-radius: 8px;
  padding: 11px 13px 26px; font-size: 13px; line-height: 1.8;
  color: var(--zx-ink); outline: none; resize: vertical; background: var(--zx-paper);
}
.cv-ta:focus { border-color: var(--zx-jade); background: #fff; box-shadow: 0 0 0 3px rgba(21, 124, 136, .1); }
.cv-ta::placeholder { color: var(--zx-ink-4); }
.ta-count {
  position: absolute; right: 12px; bottom: 8px;
  font-size: 10.5px; color: var(--zx-ink-4); font-variant-numeric: tabular-nums;
}

.cv-right { display: flex; flex-direction: column; gap: 11px; }
.f-field { display: block; }
.f-select, .f-input {
  width: 100%; height: 34px; padding: 0 11px; border-radius: 8px;
  border: 1px solid var(--zx-line); background: var(--zx-paper);
  font-size: 12.5px; color: var(--zx-ink); outline: none;
}
.f-select:focus, .f-input:focus { border-color: var(--zx-jade); background: #fff; }
.f-hint { margin-top: 5px; }
.link-btn { border: 0; background: none; padding: 0; cursor: pointer; font-size: 11px; color: var(--zx-jade); display: inline-flex; align-items: center; gap: 5px; }
.link-btn:hover { text-decoration: underline; }
.route-row { display: flex; gap: 7px; }
.route-btn {
  flex: 1; height: 32px; border-radius: 8px; cursor: pointer;
  border: 1px solid var(--zx-line); background: var(--zx-paper);
  font-size: 12px; color: var(--zx-ink-2); transition: .15s;
}
.route-btn.on { border-color: var(--zx-jade); background: var(--zx-jade-pale); color: var(--zx-jade); font-weight: 600; }

.rec-tip {
  margin-top: 12px; padding: 10px 14px; border-radius: 8px; font-size: 12px;
  background: var(--zx-jade-pale); color: var(--zx-jade); border: 1px solid rgba(21, 124, 136, .18);
}
.rec-advice { display: block; margin-top: 4px; color: var(--zx-ink-3); font-size: 11px; }

/* 提交 */
.cv-submit { display: flex; flex-direction: column; align-items: center; gap: 7px; margin: 14px 0 4px; }
.cv-go {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  height: 44px; padding: 0 46px; border-radius: 999px; border: 0; cursor: pointer;
  font-size: 14px; font-weight: 600; color: #fff;
  background: linear-gradient(135deg, #1D8E99, #0E6470);
  box-shadow: 0 8px 22px rgba(21, 124, 136, .3); transition: .2s;
}
.cv-go:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 12px 28px rgba(21, 124, 136, .4); }
.cv-go:disabled { opacity: .5; cursor: not-allowed; }
.cv-go-hint { font-size: 11px; color: var(--zx-ink-4); }

/* 结果 */
.result {
  margin-top: 18px; padding: 20px 22px; background: #fff;
  border: 1px solid var(--zx-line); border-radius: 12px; box-shadow: var(--zx-shadow-sm);
}
.res-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.res-head h2 {
  font-family: var(--zx-serif); font-size: 21px; color: var(--zx-ink);
  letter-spacing: 1px; display: flex; align-items: center; gap: 8px;
}
.res-head p { font-size: 11.5px; color: var(--zx-ink-3); margin-top: 5px; }
.res-actions { display: flex; gap: 7px; }

.lyrics {
  display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px 30px;
  background: linear-gradient(180deg, #FEFDF9, #F8F5EC);
  border: 1px solid #E9E1CE; border-radius: 10px; padding: 16px 18px;
}
.lyric-block { border-left: 2px solid var(--zx-gold); padding-left: 14px; margin-bottom: 14px; }
.lyric-block h4 {
  margin: 0 0 6px; font-size: 12px; color: var(--zx-jade);
  font-family: var(--zx-serif); letter-spacing: 1px;
}
.lyric-line { line-height: 1.95; color: var(--zx-ink); font-family: var(--zx-serif); font-size: 13.5px; }

.revise-sub { font-size: 11.5px; color: var(--zx-ink-3); margin-bottom: 9px; }
.revise-row { display: flex; gap: 8px; }
.revise-row .f-input { flex: 1; }
.versions { display: flex; gap: 7px; margin-top: 12px; flex-wrap: wrap; }
.ver-chip {
  padding: 4px 12px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--zx-line); background: #fff;
  font-size: 11.5px; color: var(--zx-ink-2);
}
.ver-chip.on { background: var(--zx-jade); border-color: var(--zx-jade); color: #fff; cursor: default; }

@media (max-width: 1000px) {
  .cv-card { grid-template-columns: 1fr; gap: 18px; }
  .steps { grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .step-line { display: none; }
  .lyrics { grid-template-columns: 1fr; }
}
</style>
