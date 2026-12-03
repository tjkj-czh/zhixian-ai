<script setup lang="ts">
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import ZChips from '../../components/ZChips.vue'
import ZField from '../../components/ZField.vue'
import { createForm } from '../../stores/catalog'
import { tone, ZX_TEST_NOTES, testIndex } from '../../stores/voiceLab'
import { useAuthStore } from '../../stores/auth'

/** AI 作曲（引擎 compose() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()

const NOTES = [25, 20, 14, 20, 8, 15, 22, 10]
const ROLL_ROWS = [120, 100, 80, 60, 100, 40, 80]

const KEYS = Array.from({ length: 28 }, (_, i) => ({
  i,
  hit: i >= 5 && i <= 19,
  label: i % 7 === 0 ? 'C' + (2 + Math.floor(i / 7)) : '',
  black: [0, 1, 3, 4, 5].includes(i % 7),
}))

function playTone() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  // 引擎 test-tone：tone(ZX_TEST_NOTES[min(testIndex,len-1)][0])
  tone((ZX_TEST_NOTES[Math.min(testIndex.value, ZX_TEST_NOTES.length - 1)] || [48])[0])
}
function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="compose">
    <section class="banner"><h1>谱韵 · AI 作曲</h1><p>旋律、和弦、调式和音域的精细化创作。</p></section>
    <ZProgress page="compose" />
    <div class="grid2">
      <section class="panel">
        <h2>旋律创作 · 主歌 A</h2>
        <div class="row between">
          <span>{{ createForm.key }} · {{ createForm.bpm }} BPM · 4/4</span>
          <button data-action="test-tone" @click="playTone"><ZIcon n="play" />试听参考音</button>
        </div>
        <div class="score">
          <span v-for="i in 16" :key="i" :style="{ left: (i - 1) * 6 + 2 + '%', top: NOTES[(i - 1) % 8] + 'px' }">♪</span>
        </div>
        <div class="keyboard">
          <div v-for="k in KEYS" :key="k.i" class="whitekey" :class="{ hit: k.hit }">{{ k.label }}<span v-if="k.black" class="blackkey"></span></div>
        </div>
        <h3>钢琴卷帘 · 示意</h3>
        <div class="daw">
          <div style="height:180px;background:repeating-linear-gradient(0deg,#254b59 0,#254b59 19px,#47717d 20px);position:relative">
            <div v-for="i in 15" :key="i" :style="{ position: 'absolute', background: '#6ebac8', borderRadius: '3px', left: (i - 1) * 6 + '%', top: ROLL_ROWS[(i - 1) % 7] + 'px', width: '5.4%', height: '17px' }"></div>
          </div>
        </div>
      </section>
      <section class="panel">
        <h2>和弦进行与音域约束</h2>
        <ZChips :items="['I (G)', 'V (D)', 'vi (Em)', 'IV (C)']" selected="I (G)" group="chord" />
        <ZField label="调性" name="key" :vals="['G 大调', 'C 大调', 'D 小调', 'A 小调']" />
        <ZField label="速度" name="bpm" vals="76" />
        <div class="notice">音域约束：示例 C3–E4。正式生成必须进行曲谱硬约束和歌声复核。</div>
        <button class="primary" data-action="go:arrange" @click="go('arrange')"><ZIcon n="arrow" />进入编曲</button>
      </section>
    </div>
  </ZWorkbench>
</template>
