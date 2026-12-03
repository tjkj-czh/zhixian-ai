<script setup lang="ts">
import { ref } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import { zxWaveRects } from '../../lib/wave'
import { createForm, lyrics } from '../../stores/catalog'
import { playing, toggle, prevTrack, nextTrack } from '../../stores/player'
import { toast } from '../../stores/ui'

/** 音乐工作站（引擎 studio() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const trackNames = ['主唱', '和声', '古筝', '钢琴', '鼓组', '弦乐', '环境氛围']
const colors = ['#45a7b8', '#8c79c5', '#c6a052', '#4f9d9b', '#b67e99', '#718cb9', '#62a6a8']
const OPTIMIZATIONS = ['加强副歌情绪', '降低两个半音', '加强古风感', '锁定主歌旋律']
const selectedClip = ref('')
const mixerVals = ref<number[]>([...trackNames, '总线'].map((_, i) => -i))

const clipWaves = trackNames.map((_, i) => zxWaveRects(100, i))

function saveProject() {
  try {
    localStorage.setItem('zx-project', JSON.stringify({ state: { ...createForm }, lyrics: lyrics.value, selectedClip: selectedClip.value }))
    toast('工程配置已保存至本地')
  } catch {
    toast('本地存储不可用，请导出工程配置')
  }
}
function exportProject() {
  const data = JSON.stringify({ state: { ...createForm }, lyrics: lyrics.value, selectedClip: selectedClip.value, prototype: true }, null, 2)
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' }))
  a.download = '知弦_工程配置.json'
  document.body.append(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(a.href)
}
function onMute(e: MouseEvent, i: number) {
  const el = e.currentTarget as HTMLElement
  el.classList.toggle('primary')
  document.getElementById('lane' + i)?.classList.toggle('mute')
}
function onSolo(e: MouseEvent, i: number) {
  const el = e.currentTarget as HTMLElement
  const active = el.classList.toggle('primary')
  trackNames.forEach((_, k) => document.getElementById('lane' + k)?.classList.toggle('mute', active && k !== i))
}
function onClip(e: MouseEvent, i: number) {
  selectedClip.value = trackNames[i]
  document.querySelectorAll<HTMLElement>('.clip').forEach((x) => { x.style.outline = '' })
  ;(e.currentTarget as HTMLElement).style.outline = '2px solid #ffdb9f'
  toast('已选中 ' + selectedClip.value + ' 音轨')
}
function goStudioBar() { void toggle() }
</script>

<template>
  <ZWorkbench page="studio">
    <section class="banner"><h1>琴坊 Studio · 音乐工作站</h1><p>专业分轨编辑、混音、局部修改与工程版本管理</p></section>
    <ZProgress page="studio" />
    <div class="row between" style="margin-bottom:15px">
      <h2>山河远歌 · V03</h2>
      <div class="row">
        <button data-action="save-project" @click="saveProject"><ZIcon n="check" />保存工程</button>
        <button class="primary" data-action="export-project" @click="exportProject"><ZIcon n="download" />导出配置</button>
      </div>
    </div>
    <div class="studio-grid" style="display:grid;grid-template-columns:minmax(0,1fr) 255px;gap:16px">
      <section class="stack">
        <div class="daw">
          <div class="toolbar">
            <button data-action="prev" @click="prevTrack()"><ZIcon n="prev" /></button>
            <button data-action="toggle" @click="goStudioBar()"><ZIcon :n="playing ? 'pause' : 'play'" /></button>
            <button data-action="next" @click="nextTrack()"><ZIcon n="next" /></button>
            <span>01:24 / 04:32</span>
            <span>　{{ createForm.bpm }} BPM · {{ createForm.key }}</span>
            <span style="margin-left:auto"><ZIcon n="sliders" /></span>
          </div>
          <div class="timeline">
            <div class="ruler">音轨 / 小节</div>
            <div class="ruler"><span v-for="i in 9" :key="i">{{ (i - 1) * 4 + 1 }}</span></div>
            <div v-for="(t, i) in trackNames" :key="t" class="track">
              <div class="track-label">
                <strong style="flex:1">{{ t }}</strong>
                <button :data-action="'mute:' + i" @click="onMute($event, i)">M</button>
                <button :data-action="'solo:' + i" @click="onSolo($event, i)">S</button>
              </div>
              <div class="track-lane" :id="'lane' + i">
                <div class="clip" :data-action="'clip:' + i" :style="{ background: colors[i], marginLeft: i === 1 ? '14%' : '0%', width: i === 1 ? '73%' : '97%' }" @click="onClip($event, i)">
                  <small>{{ t }}_v03.{{ i === 2 || i === 3 ? 'mid' : 'wav' }}</small>
                  <svg class="wave" viewBox="0 0 600 80" preserveAspectRatio="none" aria-hidden="true">
                    <rect v-for="(r, j) in clipWaves[i]" :key="j" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" />
                  </svg>
                </div>
                <div class="playhead"></div>
              </div>
            </div>
          </div>
        </div>
        <section class="panel">
          <h2>混音台</h2>
          <div class="mixers">
            <div v-for="(t, i) in [...trackNames, '总线']" :key="t" class="mixer">
              <b>{{ t }}</b><br>
              <input v-model.number="mixerVals[i]" type="range" min="-30" max="6" :aria-label="t + '音量'" data-db>
              <small>{{ mixerVals[i] }}.0 dB</small>
            </div>
          </div>
        </section>
        <section class="panel">
          <h2>歌词 · 同步预览</h2>
          <textarea id="lyricEditor" v-model="lyrics"></textarea>
        </section>
      </section>
      <aside class="stack">
        <section class="panel">
          <h2>版本管理</h2>
          <div class="notice">V03 当前版本</div>
          <p>V02 · 加强副歌情绪</p>
          <p>V01 · 初始生成</p>
          <br>
          <button data-action="save-project" @click="saveProject"><ZIcon n="plus" />创建新版本</button>
        </section>
        <section class="panel">
          <h2>AI 创作优化</h2>
          <button v-for="t in OPTIMIZATIONS" :key="t" style="width:100%;margin:5px 0" data-action="ai-demo" @click="toast('已记录界面操作；实际 AI 模型尚未接入。')"><ZIcon n="spark" />{{ t }}</button>
          <br><br>
          <textarea placeholder="描述你的局部修改需求…"></textarea>
          <button class="primary" data-action="ai-demo" @click="toast('已记录界面操作；实际 AI 模型尚未接入。')"><ZIcon n="spark" />智能修改</button>
        </section>
        <div class="notice">音轨、波形和版本为布局示意；M/S、推子可操作，未连接真实混音引擎。</div>
      </aside>
    </div>
  </ZWorkbench>
</template>
