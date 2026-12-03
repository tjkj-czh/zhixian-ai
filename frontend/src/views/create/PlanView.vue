<script setup lang="ts">
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'
import ZField from '../../components/ZField.vue'
import { createForm } from '../../stores/catalog'

/** 创作方案（引擎 plan() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="plan">
    <section class="banner"><h1>创作方案</h1><p>从情感、曲风到音乐结构，形成可编辑的创作蓝图。</p></section>
    <ZProgress page="plan" />
    <div class="grid2">
      <section class="panel">
        <h2>《村口的老树》 · 创作蓝图</h2>
        <img style="width:100%;max-height:240px;object-fit:cover;border-radius:10px" src="/assets/cover4.webp" alt="封面">
        <div class="grid2" style="margin-top:15px">
          <ZField label="调性" name="key" :vals="['G 大调', 'C 大调', 'D 小调', 'A 小调']" />
          <ZField label="速度 BPM" name="bpm" vals="76" />
          <ZField label="曲风" name="style" :vals="['国风民谣', '中国风', '抒情流行', '史诗交响']" />
          <ZField label="演唱" name="voice" :vals="['AI 歌手', '本人录唱', '授权音库']" />
        </div>
        <p>建议音区：C3–E4（示例）</p>
      </section>
      <section class="panel">
        <h2>歌曲情绪与结构</h2>
        <svg viewBox="0 0 600 180" width="100%" aria-label="情绪曲线">
          <path d="M15 140Q60 140 90 105T175 70T260 110T345 65T430 28T585 115V155H15Z" fill="#d7edf2" />
          <path d="M15 140Q60 140 90 105T175 70T260 110T345 65T430 28T585 115" fill="none" stroke="#20879b" stroke-width="3" />
        </svg>
        <div class="row between muted">前奏　 主歌 A　 副歌　 间奏　 主歌 B　 副歌　 尾奏</div>
        <h3 style="margin-top:25px">故事线索</h3>
        <textarea id="story" v-model="createForm.story" data-state="story"></textarea>
        <br><br>
        <button class="primary" data-action="go:lyrics" @click="go('lyrics')"><ZIcon n="arrow" />确认并进入歌词</button>
      </section>
    </div>
  </ZWorkbench>
</template>
