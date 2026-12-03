<script setup lang="ts">
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import { lyrics, createForm } from '../../stores/catalog'
import { toast } from '../../stores/ui'

/** AI 作词（引擎 lyric() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const SECTIONS = ['主歌 A', '主歌 B', '副歌', '间奏', '桥段', '尾奏']
const SUGGESTIONS = ['让副歌更有力量', '增加一段回忆场景', '调整为更押韵的表达', '生成备选版本']

function insertSection(t: string) {
  const el = document.getElementById('lyricEditor') as HTMLTextAreaElement | null
  if (el) {
    el.value += '\n\n[' + t + ']\n'
    lyrics.value = el.value
    el.focus()
  }
}
function saveLyrics() {
  const el = document.getElementById('lyricEditor') as HTMLTextAreaElement | null
  if (el) lyrics.value = el.value
  try {
    localStorage.setItem('zx-lyrics', lyrics.value)
    toast('歌词草稿已保存在本地')
  } catch {
    toast('当前浏览器禁止本地存储；请复制歌词或导出配置')
  }
}
function go(to: string) { location.hash = to }
void createForm
</script>

<template>
  <ZWorkbench page="lyrics">
    <section class="banner"><h1>赋词 · AI 作词</h1><p>以故事为词，以情感为韵。</p></section>
    <ZProgress page="lyrics" />
    <div class="split">
      <aside class="panel">
        <h3>歌词结构</h3>
        <button v-for="t in SECTIONS" :key="t" style="width:100%;margin:5px 0" :data-action="'insert-section:' + t" @click="insertSection(t)">{{ t }}</button>
      </aside>
      <section class="panel">
        <div class="row between"><h2>《村口的老树》</h2><span class="badge">草稿 V01</span></div>
        <textarea id="lyricEditor" v-model="lyrics" class="editor"></textarea>
        <div class="row" style="margin-top:15px">
          <button data-action="save-lyrics" @click="saveLyrics"><ZIcon n="check" />保存草稿</button>
          <button class="primary" data-action="go:compose" @click="go('compose')"><ZIcon n="arrow" />确认并进入作曲</button>
        </div>
      </section>
      <aside class="panel">
        <h3>AI 助手 · 歌词</h3>
        <button v-for="x in SUGGESTIONS" :key="x" style="width:100%;margin:5px 0" data-action="ai-demo" @click="toast('已记录界面操作；实际 AI 模型尚未接入。')"><ZIcon n="spark" />{{ x }}</button>
        <br><br>
        <textarea placeholder="输入修改建议…"></textarea>
        <button class="primary" data-action="ai-demo" @click="toast('已记录界面操作；实际 AI 模型尚未接入。')"><ZIcon n="arrow" />提交修改建议</button>
      </aside>
    </div>
  </ZWorkbench>
</template>
