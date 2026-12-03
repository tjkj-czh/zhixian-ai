<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import ZIcon from '../../components/ZIcon.vue'
import { PAGES } from '../../stores/catalog'
import { dialog, zIcon } from '../../stores/ui'

/**
 * 运营后台内容（引擎 admin() + adminTable() 的 Vue 原位移植，DOM 与类名逐字一致）。
 * 全部数字为示例（与原型逐字一致），未连接真实管理 API；筛选行为与原型 adminFilter 一致。
 */
const route = useRoute()
// 与 AdminLayout 一致：admin 路由为嵌套子路由，真实页面名取自 meta.gatePage
const page = computed(() => String(route.meta.gatePage || route.name || 'admin'))
const filter = ref('')

const STATS: Array<[string, string]> = [
  ['注册用户', '1,286'], ['今日创作', '368'], ['运行任务', '6'], ['GPU 使用率', '78%'],
]

/* 引擎 adminData（示例数据逐字一致） */
const ADMIN_DATA: Record<string, string[][]> = {
  users: [['账号', '角色', '状态'], ['演示用户 001', '创作者', '正常'], ['运营示例', '运营人员', '正常']],
  models: [['模型', '能力', '连接状态'], ['DeepSeek API', '语言理解、作词', '未配置'], ['ACE-Step', '歌曲生成', '未加载'], ['RMVPE', '音高分析', '未加载'], ['DiffSinger', '歌声合成', '未加载']],
  agents: [['角色', '职责', '状态'], ['子期', '主控与任务路由', '示意'], ['赋词', '歌词生成', '示意'], ['谱韵', '曲谱与旋律', '示意']],
  tasks: [['任务编号', '任务类型', '状态'], ['DEMO-001', '歌曲生成', '模拟排队'], ['DEMO-002', '音域分析', '模拟完成']],
  gpu: [['资源', '显存', '状态'], ['GPU-01', '24 GB（规划）', '未连接']],
  rights: [['授权对象', '用途', '状态'], ['个人声音样本', '声音分析', '待授权'], ['预置音源', '音乐制作', '待核验']],
  billing: [['账目', '计量', '状态'], ['LLM Token', '按用量', '未接入'], ['GPU 推理', '按耗时', '未接入']],
  sys: [['配置项', '值', '状态'], ['LLM Gateway', '可插拔', '待配置'], ['对象存储', 'S3 兼容', '待配置']],
}

const tableData = computed(() => ADMIN_DATA[page.value] || [])
const headers = computed(() => tableData.value[0] || [])
const rows = computed(() => tableData.value.slice(1))
const pageTitle = computed(() => PAGES[page.value] || '运营管理')

/** 引擎 adminFilter 行为：textContent 不含关键词的行加 hidden 属性（不重排 DOM） */
function rowHidden(row: string[]) {
  if (!filter.value) return false
  return !row.join('').includes(filter.value)
}

function onAdminEdit() {
  dialog('管理配置',
    '<div class="field"><label>配置名称</label><input placeholder="输入名称"></div>' +
    '<div class="field"><label>备注</label><textarea placeholder="配置说明"></textarea></div>' +
    '<div class="notice">不连接实际后台，不提交服务器。</div>' +
    `<button class="ghost" data-action="close">${zIcon('check')}关闭</button>`)
}
</script>

<template>
  <!-- 运营总览（引擎 page==='admin' 分支） -->
  <template v-if="page === 'admin'">
    <section class="banner"><h1>知弦 · 运营管理中心</h1><p>模型运维 · 任务调度 · 商业运营</p></section>
    <div class="notice">管理后台属于新增布局方案；全部数字为示例，未连接服务。</div>
    <div class="grid4">
      <div v-for="[a, b] in STATS" :key="a" class="panel"><small>{{ a }}</small><div class="stat">{{ b }}</div></div>
    </div>
    <div class="grid2" style="margin-top:18px">
      <section class="panel">
        <h2>创作任务趋势</h2>
        <svg viewBox="0 0 600 200" width="100%">
          <rect v-for="i in 12" :key="i" :x="20 + (i - 1) * 48" :y="190 - (40 + (i - 1) * 9 + ((i - 1) % 3) * 15)" width="28" :height="40 + (i - 1) * 9 + ((i - 1) % 3) * 15" rx="4" fill="#4b9eb0" />
        </svg>
      </section>
      <section class="panel">
        <h2>模型运行状态</h2>
        <table class="song-table">
          <thead><tr><th v-for="h in ADMIN_DATA.models[0]" :key="h">{{ h }}</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(r, ri) in ADMIN_DATA.models.slice(1)" :key="ri">
              <td v-for="(c, ci) in r" :key="ci">{{ c }}</td>
              <td><button class="ghost" data-action="admin-edit" @click="onAdminEdit"><ZIcon n="more" />详情</button></td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  </template>

  <!-- 其余管理页（引擎通用分支） -->
  <template v-else>
    <section class="banner"><h1>{{ pageTitle }}</h1><p>知弦运营管理 · 独立管理页面</p></section>
    <div class="notice">仅 UI 原型，未接入真实管理 API。</div>
    <section class="panel">
      <h2>{{ pageTitle }}</h2>
      <div class="row between">
        <input id="adminFilter" v-model="filter" style="max-width:320px" placeholder="输入关键词筛选">
        <button class="primary" data-action="admin-edit" @click="onAdminEdit"><ZIcon n="plus" />新增配置</button>
      </div>
      <br>
      <div id="adminTable">
        <table class="song-table">
          <thead><tr><th v-for="h in headers" :key="h">{{ h }}</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(r, ri) in rows" :key="ri" :hidden="rowHidden(r)">
              <td v-for="(c, ci) in r" :key="ci">{{ c }}</td>
              <td><button class="ghost" data-action="admin-edit" @click="onAdminEdit"><ZIcon n="more" />详情</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </template>
</template>
