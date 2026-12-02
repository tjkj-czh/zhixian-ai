<script setup lang="ts">
const items = [
  { group: '部署', rows: [['Web/Nginx', 'TLS、静态前端、API/SSE 反代、限流'], ['API/编排', '独立进程，只校验持久化提交任务'], ['数据库', 'PostgreSQL 持久卷、备份、WAL 归档'], ['对象存储', '私有桶、生命周期、版本/备份']] },
  { group: '监控', rows: [['链路追踪', 'OpenTelemetry trace_id'], ['指标', '任务成功率、排队、OOM、超时、额度'], ['日志', '结构化脱敏，不含原始音频/密钥']] },
  { group: '发布', rows: [['配置', '开发/测试/生产分离'], ['CI', '代码、依赖锁、SBOM、测试、迁移'], ['灰度', '按能力与质量开关，保留回滚']] },
]
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">系统运维</h2>
    <div class="zx-card" v-for="s in items" :key="s.group">
      <h3 class="zx-card-title">{{ s.group }}</h3>
      <div v-for="r in s.rows" :key="r[0]" class="row">
        <b>{{ r[0] }}</b><span>{{ r[1] }}</span>
      </div>
    </div>
    <div class="zx-alert info">单机可运维架构起步；备份目标建议 RPO≤24h、RTO≤4h，须以恢复演练证明。未经扩容验收不宣称 HA。</div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1000px; margin: 0 auto; }
.row { display: flex; gap: 16px; padding: 10px 0; border-bottom: 1px solid var(--zx-line); font-size: 13px; }
.row b { width: 110px; color: var(--zx-indigo); }
.row span { color: var(--zx-ink-2); }
</style>
