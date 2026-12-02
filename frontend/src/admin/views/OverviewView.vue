<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'

const data = ref<any>(null)
const error = ref('')

onMounted(async () => {
  try { data.value = await api.adminOverview() } catch (e: any) { error.value = e.message }
})
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">系统概览</h2>
    <div v-if="error" class="zx-alert error">{{ error }}</div>
    <div class="zx-grid zx-grid-4" v-if="data">
      <div v-for="k in [
        {label:'用户数', value:data.users, icon:'☺', color:'#157C88'},
        {label:'作品数', value:data.projects, icon:'▣', color:'#C9A15B'},
        {label:'声音画像', value:data.voices, icon:'◉', color:'#2A9DA8'},
        {label:'任务数', value:data.tasks, icon:'▤', color:'#123E53'},
      ]" :key="k.label" class="stat-card">
        <div class="stat-icon" :style="{background:k.color}">{{ k.icon }}</div>
        <div><b>{{ k.value }}</b><span>{{ k.label }}</span></div>
      </div>
    </div>

    <div class="zx-grid zx-grid-2" style="margin-top:18px" v-if="data">
      <div class="zx-card">
        <h3 class="zx-card-title">LLM Gateway 状态</h3>
        <div class="zx-alert" :class="data.llm_status.available ? 'success' : 'info'">
          {{ data.llm_status.available ? '● 可用' : '○ 未配置 / 降级模式（内置模板引擎）' }}
        </div>
        <div class="zx-hint">熔断失败计数：{{ data.llm_status.breaker_failures }} · 熔断器{{ data.llm_status.breaker_open?'已打开':'正常' }}</div>
        <div v-for="p in data.llm_status.providers" :key="p.name" class="provider-row">
          <b>{{ p.name }}</b> <span>{{ p.model }}</span>
          <span class="zx-tag">{{ p.capabilities.join(', ') }}</span>
        </div>
        <div class="zx-hint" style="margin-top:12px">停用 LLM 后，音域分析/目录推荐/手工词曲/导出等专业链路仍可用（V2.0 R01）。</div>
      </div>
      <div class="zx-card">
        <h3 class="zx-card-title">任务状态分布</h3>
        <div v-if="Object.keys(data.task_by_state||{}).length">
          <div v-for="(count, state) in data.task_by_state" :key="state" class="state-row">
            <span class="zx-tag">{{ state }}</span>
            <div class="state-bar"><i :style="{width: Math.min(100, count*10)+'%'}"></i></div>
            <b>{{ count }}</b>
          </div>
        </div>
        <div v-else class="zx-empty" style="padding:30px">暂无任务记录</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1200px; margin: 0 auto; }
.stat-card { display: flex; align-items: center; gap: 14px; background: #fff; border: 1px solid var(--zx-line); border-radius: 12px; padding: 18px; }
.stat-icon { width: 48px; height: 48px; border-radius: 12px; color: #fff; display: grid; place-items: center; font-size: 22px; }
.stat-card b { display: block; font-size: 26px; color: var(--zx-indigo); }
.stat-card span { font-size: 12px; color: var(--zx-ink-3); }
.provider-row { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--zx-line); font-size: 13px; }
.state-row { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; font-size: 13px; }
.state-bar { flex: 1; height: 8px; background: var(--zx-surface-2); border-radius: 4px; }
.state-bar i { display: block; height: 100%; background: var(--zx-jade); border-radius: 4px; }
</style>
