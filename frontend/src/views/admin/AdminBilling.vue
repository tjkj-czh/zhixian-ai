<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { http } from '../../api/http'

type Order = {
  id: string
  out_trade_no: string
  user_id: string
  username: string | null
  amount_cents: number
  status: string
  created_at: string | null
}
type Costs = {
  by_type: Record<string, number>
}

const reload = ref(0)
const loading = ref(true)
const pendingOrder = ref('')
const costs = ref<Costs>()
const orders = ref<Order[]>([])
const error = ref('')
const notice = ref('')
const orderStatus: Record<string, string> = {
  paid: '已人工确认',
  pending: '待确认',
  canceled: '已取消',
  refunded: '已退款',
}
const tokens = computed(() => Object.entries(costs.value?.by_type ?? {}))

function showDate(value: string | null) {
  if (!value) return '—'
  return new Date(/(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(value) ? value : value + 'Z').toLocaleString('zh-CN')
}

watch(reload, async (_, __, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  error.value = ''
  try {
    const [costResponse, orderResponse] = await Promise.all([
      http.get<Costs>('/admin/costs', { signal: controller.signal }),
      http.get<{ orders: Order[] }>('/admin/members/orders', {
        signal: controller.signal, params: { limit: 500 },
      }),
    ])
    if (!controller.signal.aborted) {
      costs.value = costResponse.data
      orders.value = orderResponse.data.orders
    }
  } catch (reason) {
    if (!controller.signal.aborted) error.value = (reason as Error).message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, { immediate: true })

const summary = computed(() => {
  const counts = { paid: 0, pending: 0, canceled: 0, refunded: 0 }
  let confirmedAmountCents = 0
  for (const order of orders.value) {
    if (Object.hasOwn(counts, order.status)) counts[order.status as keyof typeof counts]++
    if (order.status === 'paid') confirmedAmountCents += order.amount_cents
  }
  return { ...counts, confirmedAmountCents }
})

async function confirmOrder(order: Order) {
  if (pendingOrder.value) return
  const approved = window.confirm(
    '已核实订单 ' + order.out_trade_no + ' 的款项线下到账？确认后将激活会员并入账对应额度。',
  )
  if (!approved) return
  pendingOrder.value = order.id
  error.value = ''
  notice.value = ''
  try {
    const { data } = await http.post<{ note: string }>(
      '/admin/members/orders/' + order.id + '/confirm',
    )
    notice.value = data.note
    reload.value++
  } catch (reason) {
    error.value = (reason as Error).message
  } finally {
    pendingOrder.value = ''
  }
}
</script>

<template>
  <div class="stack" :aria-busy="loading">
    <div class="row">
      <button type="button" :disabled="loading" @click="reload++">刷新财务数据</button>
      <p v-if="loading" role="status">正在加载</p>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <template v-if="costs">
      <section class="panel">
        <h2>额度用量账本</h2>
        <p class="notice">显示配额账本记录的累计用量。供应商账单尚未接入。</p>
        <table class="song-table">
          <thead><tr><th>额度类型</th><th>累计使用量</th></tr></thead>
          <tbody>
            <tr v-for="[kind, value] in tokens" :key="kind">
              <td>{{ kind === 'tokens' ? 'Token' : kind }}</td><td>{{ value }}</td>
            </tr>
            <tr v-if="!tokens.length"><td colspan="2">暂无额度用量记录</td></tr>
          </tbody>
        </table>
      </section>

      <section class="panel">
        <h2>会员订单汇总</h2>
        <p class="notice">统计最近 {{ orders.length }} 笔订单。款项由管理员线下核验，系统尚未接入在线支付。</p>
        <table class="song-table">
          <thead><tr><th>订单状态</th><th>笔数及金额</th></tr></thead>
          <tbody>
            <tr><td>已人工确认</td><td>{{ summary.paid }} 笔 · {{ summary.confirmedAmountCents }} 分</td></tr>
            <tr><td>待确认</td><td>{{ summary.pending }} 笔</td></tr>
            <tr><td>已取消</td><td>{{ summary.canceled }} 笔</td></tr>
            <tr><td>已退款</td><td>{{ summary.refunded }} 笔</td></tr>
          </tbody>
        </table>
      </section>

      <section class="panel">
        <h2>最近会员订单</h2>
        <p v-if="!orders.length">暂无订单</p>
        <table v-else class="song-table">
          <thead><tr><th>订单</th><th>金额、状态及操作</th></tr></thead>
          <tbody>
            <tr v-for="order in orders" :key="order.id">
              <td>
                {{ order.username || order.user_id }}
                <div><small>{{ order.out_trade_no.slice(0, 14) }}<wbr>{{ order.out_trade_no.slice(14) }}</small></div>
                <div><small>{{ showDate(order.created_at) }}</small></div>
              </td>
              <td>
                <div>{{ order.amount_cents }} 分</div>
                <div>{{ orderStatus[order.status] || order.status }}</div>
                <button v-if="order.status === 'pending'" type="button" class="ghost"
                  :disabled="!!pendingOrder" @click="confirmOrder(order)">
                  {{ pendingOrder === order.id ? '正在确认' : '人工确认订单' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
