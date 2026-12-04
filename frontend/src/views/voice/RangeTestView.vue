<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import { record } from '../../stores/voiceRecording'
import {
  liveActive, liveEngine, liveFrame, liveMessage, liveResults, resetLive, startLive, stopLive, testIndex, zxRangeHits,
} from '../../stores/livePitch'
import {
  loadVoiceConfig, voiceConfig, zxNoteName, zxSubmitRange, zxVoiceBusy, zxVoiceErr, zxVoicePickFile,
} from '../../stores/voiceLab'

const mode = ref<'smart' | 'manual'>('smart')
const low = ref(48)
const high = ref(67)
const notes = computed(() => [Math.min(low.value, high.value), Math.max(low.value, high.value)])
onMounted(() => { void loadVoiceConfig().catch((error: Error) => { zxVoiceErr.value = error.message }) })

function submitLive() {
  void zxSubmitRange({ mode: 'live_pitch_test', hits: zxRangeHits.value.map(({ midi, confidence, duration, deviation_cents }) => ({ midi, confidence, duration, deviation_cents })), engine_version: liveEngine.value })
}
function selectMode(value: typeof mode.value) {
  stopLive()
  mode.value = value
}
</script>

<template>
  <ZWorkbench page="test">
    <section class="banner"><h1>引导式音域测试</h1><p>先热身，再跟随参考音轻声演唱；不需要勉强达到极限音高。</p></section>
    <div class="tabs">
      <button :class="{ selected: mode === 'smart' }" @click="selectMode('smart')">智能检测 · 实时基频</button>
      <button :class="{ selected: mode === 'manual' }" @click="selectMode('manual')">人工自评 · 记录音高</button>
    </div>
    <div class="grid2">
      <section v-if="mode === 'smart'" class="panel">
        <h2>智能检测 · 实时基频</h2>
        <p class="muted">参考音与麦克风检测分阶段进行，测试按半音逐步调整。</p>
        <div class="test-card">
          <div class="metric">{{ zxNoteName(testIndex) }}</div>
          <p>{{ liveMessage || '点击开始后，先听参考音，再跟唱。' }}</p>
          <div v-if="liveFrame?.midi !== undefined">实测 {{ zxNoteName(liveFrame.midi) }} · {{ Math.round((liveFrame.midi - testIndex) * 100) }} 音分 · 置信度 {{ Math.round(liveFrame.confidence * 100) }}%</div>
          <br>
          <button v-if="liveActive" data-action="range-live-stop" @click="stopLive"><ZIcon n="x" />停止检测</button>
          <button v-else class="primary" data-action="range-live-start" @click="startLive"><ZIcon n="mic" />开始智能检测</button>
          <button v-if="zxRangeHits.length >= 2 && !liveActive" class="primary" data-action="range-live-submit" :disabled="!!zxVoiceBusy" @click="submitLive"><ZIcon n="check" />提交检测结果</button>
          <button v-if="liveResults.length" data-action="range-live-reset" @click="resetLive"><ZIcon n="x" />清空结果</button>
        </div>
        <div v-for="(result, i) in liveResults.slice(-8).reverse()" :key="i" class="row between" data-range-result :data-pass="result.pass">
          <span>{{ zxNoteName(result.target) }} · 实测 {{ result.midi === null ? '无效' : zxNoteName(result.midi) }}</span>
          <span>{{ result.deviation === null ? '—' : Math.round(result.deviation) + ' 音分' }} · {{ result.duration.toFixed(2) }}s · {{ Math.round(result.confidence * 100) }}%</span>
          <b>{{ result.pass ? '达到' : '未达到' }}</b>
        </div>
      </section>
      <section v-else class="panel">
        <h2>人工自评 · 仅记录你选择的音高</h2>
        <p class="muted">选择能稳定唱出的最低音与最高音。</p>
        <label>最低音 <b>{{ zxNoteName(low) }}</b><input v-model.number="low" type="range" min="40" max="84" aria-label="最低音"></label>
        <label>最高音 <b>{{ zxNoteName(high) }}</b><input v-model.number="high" type="range" min="40" max="84" aria-label="最高音"></label>
        <p>自报音域 {{ zxNoteName(notes[0]) }} – {{ zxNoteName(notes[1]) }}</p>
        <button class="primary" data-action="range-manual-submit" :disabled="low === high || !!zxVoiceBusy" @click="zxSubmitRange({ mode: 'manual_assessment', notes })"><ZIcon n="check" />保存人工自评</button>
        <div class="notice">来源为人工自评，非声学检测。</div>
      </section>
      <section class="panel">
        <h2>录音</h2>
        <p v-if="voiceConfig" class="muted">时长 {{ voiceConfig.min_seconds }}–{{ voiceConfig.max_seconds }} 秒 · 单声道优先 · WAV</p>
        <p v-if="voiceConfig && mode === 'smart'" class="muted">置信度 ≥ {{ Math.round(voiceConfig.thresholds.min_confidence * 100) }}% · 有效发声 ≥ {{ voiceConfig.thresholds.min_duration_seconds }}s · 容差 ±{{ voiceConfig.thresholds.deviation_tolerance_cents }} 音分。</p>
        <button class="primary" data-action="record" :disabled="liveActive" @click="record"><ZIcon n="mic" />开始录音</button>
        <button data-action="voice-upload" :disabled="liveActive" @click="zxVoicePickFile"><ZIcon n="upload" />上传 WAV</button>
        <div v-if="zxVoiceBusy || zxVoiceErr" class="notice">{{ zxVoiceBusy || zxVoiceErr }}</div>
      </section>
    </div>
  </ZWorkbench>
</template>
