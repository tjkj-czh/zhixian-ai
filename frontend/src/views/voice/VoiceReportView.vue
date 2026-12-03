<script setup lang="ts">
import { computed, onMounted } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import {
  zxProfiles, zxVoiceBusy, zxVoiceErr, zxVoiceProgress, zxVoicesLoaded,
  zxLoadVoices, zxNoteName, zxActiveVoice, zxSetActiveVoice, zxVoicePickFile,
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
const cmid = computed(() => {
  const m = f.value.median_midi
  return m === undefined || m === null ? (lo.value + hi.value) / 2 : m
})
const comfort = computed(() => zxNoteName(cmid.value - 2) + ' – ' + zxNoteName(cmid.value + 2))

const bars = computed(() => [
  ['音准稳定性', f.value.stability === undefined ? 0.8 : f.value.stability],
  ['明亮度', f.value.brightness === undefined ? 0.5 : f.value.brightness],
  ['温暖度', f.value.warmth === undefined ? 0.5 : f.value.warmth],
  ['分析置信度', p.value?.confidence === undefined ? 0.8 : p.value.confidence],
  ['音域跨度', Math.min(1, (hi.value - lo.value) / 30)],
] as Array<[string, number]>)
const meta = computed(() => [
  ['声部倾向', p.value?.voice_type || '待分析'],
  ['有效音域', zxNoteName(lo.value) + ' – ' + zxNoteName(hi.value)],
  ['舒适音区', comfort.value],
])
const others = computed(() => zxProfiles.value.filter((x) => x.id !== p.value?.id))

/* 键盘（引擎 keys()） */
const KEYS = Array.from({ length: 28 }, (_, i) => ({
  i,
  hit: i >= 5 && i <= 19,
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
      <div class="notice">报告来自后端对当前声音画像的真实分析结果，仅用于创作适配。</div>
      <div class="grid2">
        <section class="panel">
          <h2>声音画像 · {{ p.name }}</h2>
          <div class="grid3">
            <div v-for="[a, b] in meta" :key="a" class="metric-card"><small>{{ a }}</small><div class="metric">{{ b }}</div></div>
          </div>
          <h3 style="margin-top:20px">音域分布</h3>
          <div class="keyboard">
            <div v-for="k in KEYS" :key="k.i" class="whitekey" :class="{ hit: k.hit }">{{ k.label }}<span v-if="k.black" class="blackkey"></span></div>
          </div>
          <small>当前有效音域 {{ zxNoteName(lo) }} – {{ zxNoteName(hi) }}，跨度 {{ Math.round((hi - lo) * 10) / 10 }} 半音</small>
          <h3 style="margin-top:20px">声音特征</h3>
          <div class="grid3">
            <div class="metric-card"><small>样本帧数</small><div class="metric">{{ f.sample_count ?? '—' }}</div></div>
            <div class="metric-card"><small>分析时长</small><div class="metric">{{ f.duration ? f.duration + 's' : '—' }}</div></div>
            <div class="metric-card"><small>来源</small><div class="metric">{{ p.source === 'test' ? '音域测试' : '录音上传' }}</div></div>
          </div>
        </section>
        <section class="panel">
          <h2>演唱能力评估</h2>
          <div v-for="[k, v] in bars" :key="k" class="scoreline">
            <span>{{ k }}</span>
            <div class="bar"><i :style="{ width: Math.max(0, Math.min(100, Math.round(v * 100))) + '%' }"></i></div>
            <b>{{ Math.round(v * 100) }}</b>
          </div>
          <div class="notice">以上指标由音高检测计算，不是声乐评级，也不代表生理条件。</div>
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
