<script setup lang="ts">
import ZHero from '../components/ZHero.vue'
import ZFeatures from '../components/ZFeatures.vue'
import ZSection from '../components/ZSection.vue'
import ZIcon from '../components/ZIcon.vue'

/** 品牌首页（引擎 v2landing 的 Vue 原位移植）。 */
const STEPS = [
  ['voice', 'mic', '认识你的声音', '音域测试 · 音色分析'],
  ['create', 'pen', '描述你的故事', '选择题材 · 输入灵感'],
  ['plan', 'music', '生成完整歌曲', '作词 · 作曲 · 编曲 · 演唱'],
]
</script>

<template>
  <div class="z-landing">
    <ZHero light />
    <ZFeatures />
    <div class="z-landing-steps">
      <h1>三步，创作一首属于你的歌</h1>
      <div>
        <a v-for="(s, i) in STEPS" :key="s[0]" :href="'#' + s[0]">
          <ZIcon :n="s[1]" /><b>{{ i + 1 }}　{{ s[2] }}</b><small>{{ s[3] }}</small>
        </a>
      </div>
    </div>
  </div>
</template>
