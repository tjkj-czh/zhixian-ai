<script setup lang="ts">
import { computed, onMounted } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import {
  zxProfiles, zxVoiceBusy, zxVoiceErr, zxVoiceProgress, zxVoicesLoaded,
  zxLoadVoices, zxNoteName, keyMidi, zxActiveVoice, zxSetActiveVoice, zxVoicePickFile,
} from '../../stores/voiceLab'
import { useAuthStore } from '../../stores/auth'

/** 声音分析报告（引擎 report() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()

onMounted(() => {
  if (auth.isLoggedIn && !zxVoicesLoaded.value && !zxVoiceBusy.value) void zxLoadVoices()
})

const p = computed(() => zxActiveVoice())
const f = computed<Record<string, any>>(() => (p.value?.features || {}) as Record<string, any>)
const lo = computed(() => Number(p.value?.min_midi))
const hi = computed(() => Number(p.value?.max_midi))
const source = computed(() => p.value?.measurement_source)
const sourceLabel = computed(() => ({
  manual_assessment: '人工自评 · 非声学检测',
  uploaded_audio: '录音上传 · 后端分析',
  live_pitch_test: '智能检测 · 浏览器实测',
}[source.value ?? ''] ?? '历史画像 · 来源未标注'))
const comfort = computed(() => {
  const min = p.value?.comfort_min_midi
  const max = p.value?.comfort_max_midi
  return typeof min === 'number' && typeof max === 'number'
    ? zxNoteName(min) + ' – ' + zxNoteName(max) : '未测量'
})
function metric(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}
const bars = computed<Array<[string, number | null]>>(() => {
  const upload = source.value === 'uploaded_audio'
  const live = source.value === 'live_pitch_test'
  return [
    ['音准稳定性', metric(upload ? f.value.stability : live ? f.value.target_stability : null)],
    ['明亮度', metric(upload ? f.value.brightness : null)],
    ['温暖度', metric(upload ? f.value.warmth : null)],
    ['分析置信度', metric(upload || live ? p.value?.confidence : null)],
    ['音域跨度', Math.min(1, (hi.value - lo.value) / 30)],
  ]
})

const meta = computed(() => [
  ['声部倾向', p.value?.voice_type || '待分析'],
  ['有效音域', zxNoteName(lo.value) + ' – ' + zxNoteName(hi.value)],
  ['舒适音区', comfort.value],
])
const others = computed(() => zxProfiles.value.filter((x) => x.id !== p.value?.id))

/* 键盘（引擎 keys()） */
const KEYS = Array.from({ length: 28 }, (_, i) => ({
  i,
  midi: keyMidi(i),
  label: i % 7 === 0 ? 'C' + (2 + Math.floor(i / 7)) : '',
  black: [0, 1, 3, 4, 5].includes(i % 7),
}))

function go(to: string) { location.hash = to }
function pick(id: string) { zxSetActiveVoice(id) }
</script>

<template>
  <ZWorkbench page="report">
    <template v-if="!p">
      <section class="banner"><h1>个人声音分析报告</h1><p>发现声音优势 · 找到适合自己的音乐方向</p></section>
      <section class="panel">
        <h2>还没有声音画像</h2>
        <p>先完成一次音域测试，或上传一段清唱，系统会生成真实的声音画像。</p>
        <br>
        <button class="primary" data-action="go:test" @click="go('test')"><ZIcon n="wave" />开始音域测试</button> <button data-action="voice-upload" @click="zxVoicePickFile()"><ZIcon n="upload" />上传声音样本</button>
        <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
        <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
      </section>
    </template>

    <template v-else>
      <section class="banner"><h1>个人声音分析报告</h1><p>发现声音优势 · 找到适合自己的音乐方向</p></section>
      <div class="notice">{{ sourceLabel }}<template v-if="p.algorithm_version"> · {{ p.algorithm_version }}</template></div>
      <div class="grid2">
        <section class="panel">
          <h2>声音画像 · {{ p.name }}</h2>
          <div class="grid3">
            <div v-for="[a, b] in meta" :key="a" class="metric-card"><small>{{ a }}</small><div class="metric">{{ b }}</div></div>
          </div>
          <h3 style="margin-top:20px">音域分布</h3>
          <div class="keyboard">
            <div v-for="k in KEYS" :key="k.i" class="whitekey" :class="{ hit: k.midi >= lo && k.midi <= hi }">{{ k.label }}<span v-if="k.black" class="blackkey"></span></div>
          </div>
          <small>当前有效音域 {{ zxNoteName(lo) }} – {{ zxNoteName(hi) }}，跨度 {{ Math.round((hi - lo) * 10) / 10 }} 半音</small>
          <h3 style="margin-top:20px">声音特征</h3>
          <div class="grid3">
            <div class="metric-card"><small>样本帧数</small><div class="metric">{{ f.sample_count ?? '—' }}</div></div>
            <div class="metric-card"><small>分析时长</small><div class="metric">{{ f.duration ? f.duration + 's' : '—' }}</div></div>
            <div class="metric-card"><small>来源</small><div class="metric">{{ sourceLabel }}</div></div>
          </div>
        </section>
        <section class="panel">
          <h2>演唱能力评估</h2>
          <div v-for="[k, v] in bars" :key="k" class="scoreline">
            <span>{{ k }}</span>
            <div class="bar"><i v-if="v !== null" :style="{ width: Math.max(0, Math.min(100, Math.round(v * 100))) + '%' }"></i></div>
            <b>{{ v === null ? '未测量' : Math.round(v * 100) }}</b>
          </div>
          <div class="notice">{{ source === "manual_assessment" ? "声部倾向与音域跨度依据自报音高。" : "指标仅用于创作适配。" }}</div>
          <button class="primary" data-action="go:recommend" @click="go('recommend')"><ZIcon n="music" />查看适合演唱的歌曲</button> <button data-action="go:test" @click="go('test')"><ZIcon n="wave" />重新测试</button> <button data-action="voice-upload" @click="zxVoicePickFile()"><ZIcon n="upload" />上传新样本</button>
        </section>
      </div>
      <div v-if="others.length" class="row">
        <button v-for="x in others" :key="x.id" :data-action="'voice-pick:' + x.id" @click="pick(x.id)"><ZIcon n="check" />{{ x.name }}</button>
      </div>
      <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
      <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
    </template>
  </ZWorkbench>
</template>
