<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '../../api'

const models = ref<any[]>([])
const error = ref('')
const probeModelId = ref('')
const busy = ref(false)
const msg = ref('')

async function load() {
  try { models.value = (await api.adminModels()).models || [] } catch (e: any) { error.value = e.message }
}
onMounted(load)

async function probe() {
  if (!probeModelId.value.trim()) return
  busy.value = true; msg.value = ''
  try {
    const res: any = await api.adminProbeModel({ model_id: probeModelId.value, provider: 'custom' })
    msg.value = `连通性：${res.health}`
    await load()
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}

async function toggle(id: string) {
  try { await api.adminToggleModel(id); await load() } catch (e: any) { error.value = e.message }
}
</script>

<template>
  <div class="admin-page">
    <h2 class="zx-section-title">模型管理</h2>
    <div v-if="error" class="zx-alert error">{{ error }}</div>

    <div class="zx-card">
      <h3 class="zx-card-title">能力注册矩阵</h3>
      <p class="zx-card-sub">模型版本锁定到代码提交、权重摘要与运行镜像；未声明或未实测能力默认关闭（V2.0 R05）。</p>
      <div class="zx-flex zx-gap-8" style="margin-bottom:16px">
        <input v-model="probeModelId" class="zx-input" placeholder="输入 model_id 测试连通性，例如 deepseek-chat" />
        <button class="zx-btn zx-btn-primary" :disabled="busy" @click="probe"><span v-if="busy" class="zx-spinner"></span>连通测试</button>
      </div>
      <div v-if="msg" class="zx-alert info">{{ msg }}</div>

      <table class="model-table" v-if="models.length">
        <thead><tr><th>模型</th><th>供应商</th><th>能力</th><th>健康</th><th>状态</th><th></th></tr></thead>
        <tbody>
          <tr v-for="m in models" :key="m.id">
            <td><b>{{ m.model_id }}</b></td>
            <td>{{ m.provider }}</td>
            <td><span class="zx-tag" v-for="c in m.capabilities" :key="c">{{ c }}</span></td>
            <td><span class="zx-tag" :class="m.health==='healthy'?'':'gold'">{{ m.health }}</span></td>
            <td>{{ m.enabled ? '启用' : '停用' }}</td>
            <td><button class="zx-btn btn-sm" @click="toggle(m.model_id)">{{ m.enabled?'停用':'启用' }}</button></td>
          </tr>
        </tbody>
      </table>
      <div v-else class="zx-empty" style="padding:30px">
        <div class="icon">◉</div>
        <div>暂无注册模型。在 backend/.env 配置 LLM_API_KEY 后，主语言模型会自动出现在 LLM Gateway；其他模型可通过连通测试注册。</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-page { max-width: 1100px; margin: 0 auto; }
.model-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.model-table th { text-align: left; color: var(--zx-ink-3); padding: 10px; border-bottom: 1px solid var(--zx-line); font-weight: 500; }
.model-table td { padding: 12px 10px; border-bottom: 1px solid var(--zx-line); }
.model-table .zx-tag { margin-right: 4px; }
</style>
