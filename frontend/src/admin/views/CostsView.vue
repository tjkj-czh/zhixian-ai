<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'
const data = ref<any>(null)
const error = ref('')
onMounted(async () => { try { data.value = await api.adminCosts() } catch (e: any) { error.value = e.message } })
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">计费与成本</h2>
    <div v-if="error" class="zx-alert error">{{ error }}</div>
    <div class="zx-card" v-if="data">
      <h3 class="zx-card-title">用量账本</h3>
      <div class="zx-grid zx-grid-3">
        <div class="stat"><b>{{ data.total_tokens_used }}</b><span>累计 Token 用量</span></div>
        <div class="stat"><b>{{ Object.keys(data.by_type||{}).length }}</b><span>账目类型</span></div>
        <div class="stat"><b>¥0</b><span>虚构金额（不展示）</span></div>
      </div>
      <div class="zx-alert info" style="margin-top:18px">{{ data.note }}</div>
      <div v-for="(v,k) in data.by_type" :key="k" class="zx-between" style="padding:10px 0;border-bottom:1px solid var(--zx-line)">
        <span>{{ k }}</span><b>{{ v }}</b>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1000px; margin: 0 auto; }
.stat { background: var(--zx-surface-2); border-radius: 12px; padding: 20px; text-align: center; }
.stat b { display: block; font-size: 28px; color: var(--zx-jade); }
.stat span { font-size: 12px; color: var(--zx-ink-3); }
</style>
