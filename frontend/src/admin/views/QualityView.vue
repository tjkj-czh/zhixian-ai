<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'
const logs = ref<any[]>([])
onMounted(async () => { try { logs.value = (await api.adminAudit()).logs || [] } catch {} })
const gates = [
  { code: 'G0', name: '架构/模型', desc: 'R01–R12 处理责任、模型许可证据、中文/音域/歌声 POC', status: '设计完成' },
  { code: 'G1', name: '基础与安全', desc: 'API/契约/迁移、任务恢复、跨租户、密钥与撤权测试', status: '待验收' },
  { code: 'G2', name: '音乐质量', desc: '严格音域、精细编辑、真实播放与导出', status: '待验收' },
  { code: 'G3', name: '商用上线', desc: '成本稳定性、备份演练、法务审查、P0 清零', status: '未开始' },
]
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">质量与合规</h2>
    <div class="zx-card">
      <h3 class="zx-card-title">上线门禁</h3>
      <div v-for="g in gates" :key="g.code" class="gate">
        <span class="gate-code">{{ g.code }}</span>
        <div><b>{{ g.name }}</b><div class="zx-hint">{{ g.desc }}</div></div>
        <span class="zx-tag" :class="g.status==='设计完成'?'':'gold'">{{ g.status }}</span>
      </div>
      <div class="zx-alert info">本系统为设计评审与实现基线，不代表已通过生产验收；P0 门禁须凭测试记录逐项关闭。</div>
    </div>
    <div class="zx-card">
      <h3 class="zx-card-title">审计日志</h3>
      <div v-if="logs.length" class="log-list">
        <div v-for="l in logs.slice(0,15)" :key="l.id" class="log-row">
          <span class="mono">{{ l.action }}</span>
          <span class="zx-hint">{{ l.target }}</span>
          <span class="zx-hint">{{ new Date(l.created_at).toLocaleString() }}</span>
        </div>
      </div>
      <div v-else class="zx-empty" style="padding:24px">暂无审计记录</div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1000px; margin: 0 auto; }
.gate { display: flex; align-items: center; gap: 14px; padding: 12px 0; border-bottom: 1px solid var(--zx-line); }
.gate-code { font-weight: 700; color: var(--zx-jade); width: 40px; }
.gate b { color: var(--zx-indigo); }
.gate .zx-tag { margin-left: auto; }
.log-row { display: flex; gap: 14px; padding: 8px 0; border-bottom: 1px solid var(--zx-line); font-size: 13px; }
.mono { font-family: monospace; color: var(--zx-jade); }
</style>
