<script setup lang="ts">
import ZIcon from '../components/ZIcon.vue'
import ZWorkbench from '../components/ZWorkbench.vue'
import { toast } from '../stores/ui'

/** 会员中心（引擎 member() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const PLANS: Array<[string, string, string, string]> = [
  ['体验版', '免费', '基础声音测试', '体验歌曲生成'],
  ['知弦 Pro', '待定', '更多创作额度', '高品质音频导出'],
  ['知弦 Max', '待定', '专业多轨工作站', '商业授权按条款确认'],
]
</script>

<template>
  <ZWorkbench page="member">
    <section class="banner"><h1>会员方案</h1><p>探索更多创作可能。</p></section>
    <div class="notice">以下套餐仅用于界面设计评审，未确定正式价格或收费政策。</div>
    <div class="grid3">
      <section v-for="[a, b, c, d] in PLANS" :key="a" class="panel">
        <h2>{{ a }}</h2>
        <div class="metric">{{ b }}</div>
        <br>
        <p>✓ {{ c }}</p>
        <p>✓ {{ d }}</p>
        <br>
        <button class="primary" data-action="member-demo" @click="toast('正式套餐与权益待运营确认。')"><ZIcon n="arrow" />了解权益</button>
      </section>
    </div>
  </ZWorkbench>
</template>
