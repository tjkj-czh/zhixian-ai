<script setup lang="ts">
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import { createForm } from '../../stores/catalog'
import { record } from '../../stores/voiceRecording'
import { useAuthStore } from '../../stores/auth'

/** AI 演唱（引擎 sing() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()

const CARDS: Array<[string, string, string]> = [
  ['AI 歌手', 'music', '使用授权的预置音库'],
  ['本人录唱', 'mic', '录制清唱或伴奏跟唱'],
  ['授权音库', 'lock', '需明确授权并完成音库验证'],
]

const KEYS = Array.from({ length: 28 }, (_, i) => ({
  i,
  hit: i >= 5 && i <= 19,
  label: i % 7 === 0 ? 'C' + (2 + Math.floor(i / 7)) : '',
  black: [0, 1, 3, 4, 5].includes(i % 7),
}))

function choose(t: string) {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  createForm.voice = t
}
function go(to: string) { location.hash = to }
function onRecord() {
  if (!auth.isLoggedIn) { auth.openAuthDialog('login'); return }
  void record()
}
</script>

<template>
  <ZWorkbench page="sing">
    <section class="banner"><h1>天籁 · AI 演唱</h1><p>使用 AI 歌手、本人录唱或经授权的个人音库。</p></section>
    <ZProgress page="sing" />
    <div class="grid3">
      <section v-for="[t, i, d] in CARDS" :key="t" class="panel test-card">
        <ZIcon :n="i" />
        <h2>{{ t }}</h2>
        <p>{{ d }}</p>
        <br>
        <button :class="createForm.voice === t ? 'primary' : ''" :data-action="'choose-voice:' + t" @click="choose(t)"><ZIcon n="check" />选择</button>
      </section>
    </div>
    <div class="stack" style="margin-top:20px">
      <section class="panel">
        <h2>当前演唱配置</h2>
        <p>演唱方式：{{ createForm.voice }}</p>
        <div class="keyboard">
          <div v-for="k in KEYS" :key="k.i" class="whitekey" :class="{ hit: k.hit }">{{ k.label }}<span v-if="k.black" class="blackkey"></span></div>
        </div>
        <div class="notice">用户的普通声音样本不能直接视为已训练、已授权的个人歌声模型。</div>
        <button data-action="record" @click="onRecord"><ZIcon n="mic" />录制人声</button> <button class="primary" data-action="go:studio" @click="go('studio')"><ZIcon n="arrow" />进入音乐工作站</button>
      </section>
    </div>
  </ZWorkbench>
</template>
