<script setup lang="ts">
const roles = [
  { name: '声音', desc: '测评、画像、音域分析', icon: '◉' },
  { name: '推荐', desc: '曲目适配、合法目录', icon: '♫' },
  { name: '策划', desc: '题材/情绪/曲风方案', icon: '✦' },
  { name: '作词', desc: '歌词段落、押韵', icon: '✎' },
  { name: '作曲', desc: '旋律、调式、和弦', icon: '♪' },
  { name: '编曲', desc: '配器、音源、混音', icon: '▤' },
  { name: '演唱', desc: '歌声合成、录唱', icon: '◈' },
  { name: '制作', desc: '工程资产、版本', icon: '▣' },
  { name: '质检', desc: '音域/歌词/音频校验', icon: '✓' },
]
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">智能体与工作流</h2>
    <div class="zx-card">
      <h3 class="zx-card-title">九角色逻辑视图</h3>
      <p class="zx-card-sub">单一逻辑主控 + 九个职责角色；不必部署九套大模型，智能体不允许自由执行任意代码（V2.0）。</p>
      <div class="zx-grid zx-grid-3">
        <div v-for="r in roles" :key="r.name" class="role-card">
          <span class="ico">{{ r.icon }}</span>
          <b>{{ r.name }}</b>
          <span class="zx-hint">{{ r.desc }}</span>
        </div>
      </div>
      <div class="zx-alert info" style="margin-top:18px">
        Prompt 版本化、角色白名单、参数 Schema、风险级别；模型只能提出计划，服务端负责鉴权、验证与执行。
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1100px; margin: 0 auto; }
.role-card { border: 1px solid var(--zx-line); border-radius: 12px; padding: 18px; display: flex; flex-direction: column; gap: 6px; }
.role-card .ico { font-size: 24px; color: var(--zx-jade); }
.role-card b { color: var(--zx-indigo); }
</style>
