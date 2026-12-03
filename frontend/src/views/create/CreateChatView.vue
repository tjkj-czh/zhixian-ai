<script setup lang="ts">
import { ref } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import ZChips from '../../components/ZChips.vue'
import ZField from '../../components/ZField.vue'
import { createForm, chatMessages } from '../../stores/catalog'

/** 子期创作对话（引擎 create()（renderers['create-chat']）的 Vue 原位移植，DOM 与类名逐字一致）。 */
const chatInput = ref('')

function send() {
  const t = chatInput.value.trim()
  if (t) {
    chatMessages.value.push(t)
    createForm.story = t
    chatInput.value = ''
  }
}
function resetChat() { chatMessages.value = [] }
function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="create-chat">
    <section class="banner"><h1>子期 · AI 音乐创作</h1><p>每个故事，都值得一首歌。</p></section>
    <ZProgress page="create-chat" />
    <div class="split">
      <aside class="panel">
        <h3>创作设置</h3>
        <div class="field"><label>创作模式</label><ZChips :items="['智能创作', '专业创作', '本地创作']" :selected="createForm.mode" group="mode" /></div>
        <label>题材</label>
        <ZChips :items="['爱情', '思乡', '风景', '战争', '励志', '赞美', '人生', '自定义']" :selected="createForm.theme" group="theme" />
        <ZField label="音乐风格" name="style" :vals="['国风民谣', '中国风', '抒情流行', '史诗交响', '摇滚', '轻音乐']" />
        <ZField label="演唱方式" name="voice" :vals="['AI 歌手', '本人录唱', '授权音库']" />
        <div class="notice">声音档案：示例 A2–G4</div>
      </aside>
      <section class="panel chat">
        <div class="row between"><h3>子期 · 创作助手</h3><button data-action="reset-chat" @click="resetChat"><ZIcon n="plus" />新对话</button></div>
        <div class="msg">你好，我是子期。告诉我你的故事、情绪和希望表达的画面，我们一起把它谱成歌。</div>
        <div class="msg user">{{ createForm.story }}</div>
        <div class="msg">可从题材、曲风、演唱方式开始调整。确认后进入创作方案。</div>
        <template v-for="(x, i) in chatMessages" :key="i">
          <div class="msg user">{{ x }}</div>
          <div class="msg">已将这条修改意见记录到本地原型。实际 LLM 尚未连接。</div>
        </template>
        <div class="composer">
          <textarea id="chatInput" v-model="chatInput" placeholder="输入你的故事或修改意见…"></textarea>
          <div class="row between"><small>本地原型 · 未接入 LLM</small><button class="primary" data-action="chat" @click="send"><ZIcon n="arrow" />发送</button></div>
        </div>
      </section>
      <aside class="panel">
        <h3>创作方案预览</h3>
        <img style="width:100%;border-radius:9px" src="/assets/cover4.webp" alt="创作封面">
        <h3 style="margin-top:15px">《村口的老树》</h3>
        <p>题材：{{ createForm.theme }}</p>
        <p>曲风：{{ createForm.style }}</p>
        <p>调性：{{ createForm.key }}</p>
        <p>速度：{{ createForm.bpm }} BPM</p>
        <p>核心音区：C3–E4</p>
        <hr style="border:0;border-top:1px solid #dce9ee">
        <small>可先预览方案，再逐步制作。</small>
        <br><br>
        <button class="primary" data-action="go:plan" @click="go('plan')"><ZIcon n="spark" />生成方案预览</button>
      </aside>
    </div>
  </ZWorkbench>
</template>
