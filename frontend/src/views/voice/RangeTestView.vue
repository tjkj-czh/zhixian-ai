<script setup lang="ts">
import { computed, onMounted } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import { zxWaveRects } from '../../lib/wave'
import {
  ZX_TEST_NOTES, zxNoteName, zxRangeHits, testIndex, zxVoiceBusy, zxVoiceErr,
  zxVoiceProgress, tone, record, zxSubmitRange,
} from '../../stores/voiceLab'
import { toast } from '../../stores/ui'
import { useAuthStore } from '../../stores/auth'

/** 音域测试（引擎 test() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()
const waveBars = zxWaveRects(95, 1)

const step = computed(() => Math.min(testIndex.value, ZX_TEST_NOTES.length - 1))
const note = computed(() => ZX_TEST_NOTES[step.value])
const hit = computed(() => zxRangeHits.value.includes(note.value[0]))
const used = computed(() => zxRangeHits.value.slice().sort((a, b) => a - b).map(zxNoteName).join(' · '))

/* 键盘（引擎 keys()）：28 个白键，5–19 号命中态，0/1/3/4/5 号带黑键 */
const KEYS = Array.from({ length: 28 }, (_, i) => ({
  i,
  hit: i >= 5 && i <= 19,
  label: i % 7 === 0 ? 'C' + (2 + Math.floor(i / 7)) : '',
  black: [0, 1, 3, 4, 5].includes(i % 7),
}))

function noteAction(i: number) {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  tone(36 + 12 * Math.floor(i / 7) + [0, 2, 4, 5, 7, 9, 11][i % 7])
}
function onTone() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  tone(note.value[0])
}
function onHit() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  const n = ZX_TEST_NOTES[Math.min(testIndex.value, ZX_TEST_NOTES.length - 1)]
  if (!zxRangeHits.value.includes(n[0])) zxRangeHits.value = [...zxRangeHits.value, n[0]]
  toast('已记录 ' + n[1])
}
function onNext() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  if (testIndex.value < ZX_TEST_NOTES.length - 1) testIndex.value++
  else toast('已经是最高音；可以提交结果或清空重测')
}
function onReset() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  zxRangeHits.value = []
}
function onSubmit() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  void zxSubmitRange()
}
function onRecord() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  void record()
}
</script>

<template>
  <ZWorkbench page="test">
    <section class="banner"><h1>引导式音域测试</h1><p>先热身，再跟随钢琴音阶轻声演唱；不需要勉强达到极限音高。</p></section>
    <div class="grid2">
      <section class="panel">
        <h2>音阶跟唱 · 第 {{ step + 1 }} / {{ ZX_TEST_NOTES.length }} 步</h2>
        <div class="test-card">
          <div class="metric" style="font-size:65px">{{ note[1] }}</div>
          <p>听取参考音，跟唱约 3 秒；能稳定唱出就点「能唱」</p>
          <br>
          <!-- 引擎模板为 `${B()} ${B()} ${B()}`：相邻 inline-flex 按钮之间存在实空格。
               多行书写会被 Vue 的 whitespace-condense 清除，必须保持单行。 -->
          <button class="primary" data-action="test-tone" @click="onTone"><ZIcon n="play" />播放参考音</button> <button :class="hit ? 'primary' : ''" :data-action="'range-hit:' + note[0]" @click="onHit"><ZIcon n="check" />{{ hit ? '已记录' : '能唱，记录' }}</button> <button data-action="test-next" @click="onNext"><ZIcon n="arrow" />下一音</button>
        </div>
        <h3 style="margin-top:16px">已记录 {{ zxRangeHits.length }} 个音</h3>
        <p class="muted">{{ used || '还没有记录，从低音区慢慢往上试' }}</p>
        <div class="keyboard">
          <div v-for="k in KEYS" :key="k.i" class="whitekey" :class="{ hit: k.hit }" :data-action="'note:' + k.i" @click="noteAction(k.i)">{{ k.label }}<span v-if="k.black" class="blackkey"></span></div>
        </div>
        <div v-if="zxVoiceBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
        <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>
      </section>
      <section class="panel">
        <h2>录制或直接提交</h2>
        <svg class="wave" viewBox="0 0 600 80" preserveAspectRatio="none" aria-label="示意波形">
          <rect v-for="(r, i) in waveBars" :key="i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" />
        </svg>
        <p class="muted">也可以录制一段清唱，由后端做真实音高检测。</p>
        <br>
        <button class="primary" data-action="record" @click="onRecord"><ZIcon n="mic" />录制跟唱</button> <button :class="zxRangeHits.length >= 2 ? 'primary' : ''" data-action="range-submit" @click="onSubmit"><ZIcon n="check" />提交测试结果</button> <button data-action="range-reset" @click="onReset"><ZIcon n="x" />清空记录</button>
        <div class="notice">至少记录 2 个能稳定演唱的音高才能提交；结果会保存为一份声音画像。</div>
      </section>
    </div>
  </ZWorkbench>
</template>
