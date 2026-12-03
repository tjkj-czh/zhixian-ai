<script setup lang="ts">
import ZHero from '../components/ZHero.vue'
import ZFeatures from '../components/ZFeatures.vue'
import ZSection from '../components/ZSection.vue'
import ZIcon from '../components/ZIcon.vue'
import { vtabClick, playSong } from '../lib/actions'

/** 精简首页（引擎 v2compact 的 Vue 原位移植）。 */
const TABS = ['推荐歌曲', '热门专辑', '精选歌单', '新歌首发']
const CARDS: Array<[string, string, number]> = [
  ['山河入梦', '中国风 · 抒情', 0],
  ['归雁', '思乡 · 民谣', 1],
  ['烽火长歌', '战争 · 史诗', 8],
  ['月下清弦', '古风 · 轻音乐', 4],
  ['春风如许', '治愈 · 流行', 9],
]
const STEPS = [
  ['voice', 'mic', '认识你的声音', '音域测试 · 音色分析'],
  ['create', 'pen', '描述你的故事', '选择题材 · 输入灵感'],
  ['plan', 'music', '生成完整歌曲', '作词 · 作曲 · 编曲 · 演唱'],
]
</script>

<template>
  <div class="z-compact">
    <ZHero />
    <ZFeatures />
    <ZSection title="为你推荐">
      <div class="z-tabs">
        <button v-for="(t, i) in TABS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'recommend')">{{ t }}</button>
      </div>
    </ZSection>
    <div class="z-cards " :style="{ '--cols': 5 }">
      <article v-for="(it, i) in CARDS" :key="i" class="z-card">
        <div class="z-art">
          <img class="" :src="`/assets/dark${it[2]}.webp`" alt="">
          <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(it[2] % 6, { title: it[0], art: 'dark' + it[2] })">
            <ZIcon n="play" />
          </button>
        </div>
        <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
      </article>
    </div>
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
