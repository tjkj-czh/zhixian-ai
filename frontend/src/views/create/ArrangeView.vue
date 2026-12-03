<script setup lang="ts">
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import ZProgress from '../../components/ZProgress.vue'

/** 智能编曲（引擎 arrange() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const INSTRUMENTS = ['木吉他（主伴奏）', '钢琴（和弦）', '大提琴（旋律）', '鼓组（节奏）', '古筝（装饰音）', '弦乐（情绪层）']
const SECTIONS = ['前奏', '主歌 A', '副歌', '间奏', '主歌 B', '尾奏']

function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="arrange">
    <section class="banner"><h1>和鸣 · 智能编曲</h1><p>配置配器、节奏与段落，构建音乐层次。</p></section>
    <ZProgress page="arrange" />
    <div class="grid2">
      <section class="panel">
        <h2>乐器配器</h2>
        <div v-for="(t, i) in INSTRUMENTS" :key="t" class="row" style="padding:11px;border-bottom:1px solid #e4eff2">
          <input type="checkbox" :checked="i < 4">
          <ZIcon n="music" />
          <span style="flex:1">{{ t }}</span>
          <input type="range" :value="65 - i * 5" aria-label="音量">
        </div>
      </section>
      <section class="panel">
        <h2>段落与伴奏</h2>
        <div v-for="(t, i) in SECTIONS" :key="t" class="row between" style="padding:9px;border-bottom:1px solid #e5eff2">
          <b>{{ t }}</b>
          <small>{{ i === 2 ? '强化动态' : '自然推进' }}</small>
          <span class="badge">{{ i === 2 ? 16 : 8 }} 小节</span>
        </div>
        <br>
        <button class="primary" data-action="go:sing" @click="go('sing')"><ZIcon n="arrow" />进入演唱制作</button>
      </section>
    </div>
  </ZWorkbench>
</template>
