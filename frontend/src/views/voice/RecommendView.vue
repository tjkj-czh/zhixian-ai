<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import {
  zxVoiceBusy, zxVoiceErr, zxVoiceProgress, zxVoicesLoaded,
  zxLoadVoices, zxLoadReco, zxActiveVoice, zxRecoData, zxRecoProfile, zxRecoTopic,
} from '../../stores/voiceLab'
import { useAuthStore } from '../../stores/auth'

/** 曲风推荐（引擎 recommend() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()

onMounted(() => {
  if (auth.isLoggedIn && !zxVoicesLoaded.value && !zxVoiceBusy.value) void zxLoadVoices()
})

const p = computed(() => zxActiveVoice())
const vs = computed<Record<string, any>>(() => (zxRecoData.value?.voice_summary || {}) as Record<string, any>)
const key = computed<Record<string, any>>(() => (zxRecoData.value?.key_suggestion || {}) as Record<string, any>)
const topics = ['思乡', '爱情', '风景', '战争', '悲壮', '赞美']
const recs = computed(() => {
  const list = (zxRecoData.value?.recommendations || []) as Array<Record<string, any>>
  return list.length
    ? list.map((r) => ({ style: r.style, mood: r.mood || '', bpm: r.bpm, score: Math.round((r.score || 0) * 100), description: r.description || '' }))
    : null
})

// 与原型一致：无数据且当前画像未计算过时自动触发（setTimeout(zxLoadReco,0) 的等价实现）
watch(
  () => [p.value?.id, zxRecoData.value] as const,
  ([id]) => {
    if (id && !zxRecoData.value && zxRecoProfile.value !== id && !zxVoiceBusy.value) void zxLoadReco()
  },
  { immediate: true },
)

function pickTopic(t: string) {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  zxRecoTopic.value = t
  zxRecoData.value = null
  zxRecoProfile.value = ''
  void zxLoadReco()
}
function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="recommend">
    <template v-if="!p">
      <section class="banner"><h1>寻音 · 找到你的知音</h1><p>结合音域、舒适音区、音乐偏好进行匹配。</p></section>
      <section class="panel">
        <h2>还没有声音画像</h2>
        <p>推荐需要一份真实的声音画像作为依据。</p>
        <br>
        <button class="primary" data-action="go:test" @click="go('test')"><ZIcon n="wave" />开始音域测试</button> <button data-action="voice-upload" @click="go('voice')"><ZIcon n="upload" />上传声音样本</button>
        <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
        <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
      </section>
    </template>

    <template v-else-if="!zxRecoData">
      <section class="banner"><h1>寻音 · 找到你的知音</h1><p>结合音域、舒适音区、音乐偏好进行匹配。</p></section>
      <section class="panel">
        <h2>正在计算推荐</h2>
        <p>正在按「{{ p.name }}」的音域与题材偏好计算匹配。</p>
        <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
        <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
      </section>
    </template>

    <template v-else>
      <section class="banner"><h1>寻音 · 找到你的知音</h1><p>结合音域、舒适音区、音乐偏好进行匹配。</p></section>
      <div class="notice">推荐由后端依据当前声音画像实时计算，不使用预设匹配率。</div>
      <section class="panel">
        <h2>适合你的创作方向</h2>
        <div class="tabs">
          <button v-for="t in topics" :key="t" :class="{ selected: t === zxRecoTopic }" :data-action="'reco-topic:' + t" @click="pickTopic(t)">{{ t }}</button>
        </div>
        <div class="grid3">
          <div class="metric-card"><small>声部</small><div class="metric">{{ vs.voice_type || p.voice_type || '—' }}</div></div>
          <div class="metric-card"><small>音域</small><div class="metric">{{ vs.range || '—' }}</div></div>
          <div class="metric-card"><small>建议调性</small><div class="metric">{{ (key.key || '—') + ' ' + (key.mode === 'minor' ? '小调' : '大调') }}</div></div>
        </div>
        <h3 style="margin-top:20px">推荐曲风</h3>
        <template v-if="recs">
          <div v-for="(r, i) in recs" :key="i">
            <div class="row between"><span><b>{{ r.style }}</b> · {{ r.mood }} · {{ r.bpm }} BPM</span><b>{{ r.score }}%</b></div>
            <p class="muted">{{ r.description }}</p>
          </div>
        </template>
        <p v-else>暂无推荐结果</p>
        <div class="notice">{{ zxRecoData.advice || '' }}</div>
        <p class="muted">{{ zxRecoData.catalog_note || '' }}</p>
        <button class="primary" data-action="go:create" @click="go('create')"><ZIcon n="music" />带着这些参数去创作</button> <button data-action="go:report" @click="go('report')"><ZIcon n="chart" />查看声音报告</button>
      </section>
      <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
      <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
    </template>
  </ZWorkbench>
</template>
