<script setup lang="ts">
const sections = [
  { title: '题材库', desc: '战争 / 风景 / 爱情 / 悲壮 / 思乡 / 赞美', count: '6 类', icon: '✦' },
  { title: '曲风库', desc: '抒情流行 / 民谣 / 摇滚 / 史诗交响 / 古风…', count: '14 种', icon: '♫' },
  { title: '乐器 / 音源目录', desc: '需独立验权，记录授权期限', count: '配置中', icon: '◈' },
  { title: '曲谱库', desc: '合法来源 + rights_id，无样本时只推荐风格/原创', count: '原创模板', icon: '▤' },
]
const rules = ['清晰清唱优先，先检测静音/削波/噪声/伴奏干扰', '逐音阶跟唱、长音、节奏测试分别记录目标音符与时间', '舒适音区结合多次稳定跟唱与主观舒适度，不用单一极值', '低置信度不出确定结论，说话样本只给暂定画像']
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">声音与音乐知识</h2>
    <div class="zx-card">
      <h3 class="zx-card-title">知识目录</h3>
      <div class="zx-grid zx-grid-2">
        <div v-for="s in sections" :key="s.title" class="zx-card knowledge">
          <div class="zx-flex zx-between">
            <span class="ico">{{ s.icon }}</span>
            <span class="zx-tag">{{ s.count }}</span>
          </div>
          <b>{{ s.title }}</b>
          <div class="zx-hint">{{ s.desc }}</div>
        </div>
      </div>
    </div>
    <div class="zx-card">
      <h3 class="zx-card-title">画像规则版本</h3>
      <div v-for="(r,i) in rules" :key="i" class="rule-row"><span>{{ i+1 }}</span>{{ r }}</div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1000px; margin: 0 auto; }
.knowledge { box-shadow: none; background: var(--zx-surface-2); }
.knowledge .ico { font-size: 26px; color: var(--zx-jade); }
.knowledge b { display: block; margin: 10px 0 4px; color: var(--zx-indigo); }
.rule-row { display: flex; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--zx-line); font-size: 13px; }
.rule-row span { color: var(--zx-jade); font-weight: 600; }
</style>
