<template>
  <section class="page" data-module="post_wedding" data-flow="supplement-signoff">
    <header class="page-head">
      <div>
        <h2>成片补交工单</h2>
        <p class="page-desc">
          先按成片补交工单把实际片段关联到必交镜头，再在善后收尾签收。
          同一缺片只允许一个有效完结；重复提交或片段资格无效时可继续核对未解决的工单。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="flow-refresh" type="button" @click="reload">刷新工单</button>
      </div>
    </header>

    <form class="filter-bar" @submit.prevent="reload">
      <label class="filter-item">
        <span>婚礼环节</span>
        <select v-model="filters.婚礼环节" data-testid="filter-segment">
          <option value="">全部环节</option>
          <option v-for="segment in segments" :key="segment" :value="segment">{{ segment }}</option>
        </select>
      </label>
      <label class="filter-item">
        <span>工单状态</span>
        <select v-model="filters.状态" data-testid="filter-status">
          <option value="">全部状态</option>
          <option v-for="status in statuses" :key="status" :value="status">{{ status }}</option>
        </select>
      </label>
      <label class="filter-item">
        <span>开单摄影组</span>
        <select v-model="openGroup" data-testid="filter-group">
          <option v-for="group in groups" :key="group.id" :value="group.摄影组">
            {{ group.摄影组 }}（{{ group.授权状态 }}）
          </option>
        </select>
      </label>
      <button class="btn primary" data-testid="query" type="submit">查询</button>
    </form>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <h3>待开单缺片</h3>
    <div class="table-scroll"><table class="data-table delivery-table">
      <thead>
        <tr>
          <th>婚礼环节</th>
          <th>必交镜头</th>
          <th>欠交日期</th>
          <th>补交状态</th>
          <th>可关联素材</th>
          <th>开单</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in missingRequirements"
          :key="String(row.id)"
          :data-testid="`missing-${row.id}`"
        >
          <td>{{ row.婚礼环节 }}</td>
          <td>{{ row.必交镜头 }}</td>
          <td>{{ row.欠交日期 }}</td>
          <td>{{ row.补交状态 }}</td>
          <td>
            <span v-if="row.可用素材.length">
              {{ row.可用素材.map((item) => `${item.素材编号}（${item.摄影组}）`).join('、') }}
            </span>
            <span v-else class="muted">仍在催交</span>
          </td>
          <td>
            <button
              class="link"
              type="button"
              :data-testid="`open-${row.id}`"
              @click="openFor(row.id)"
            >
              按{{ openGroup }}开补交工单
            </button>
          </td>
        </tr>
        <tr v-if="!missingRequirements.length">
          <td colspan="6" class="empty-state">没有待开单的缺片</td>
        </tr>
      </tbody>
    </table></div>

    <h3>补交工单</h3>
    <div class="table-scroll"><table class="data-table delivery-table">
      <thead>
        <tr>
          <th>工单编号</th>
          <th>婚礼环节</th>
          <th>必交镜头</th>
          <th>欠交日期</th>
          <th>认领摄影组</th>
          <th>状态</th>
          <th>关联片段</th>
          <th>签收结果</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="order in rows"
          :key="String(order.id)"
          :data-testid="`order-${order.id}`"
          :data-status="order.状态"
        >
          <td>{{ order.工单编号 }}</td>
          <td>{{ order.婚礼环节 }}</td>
          <td>{{ order.必交镜头 }}</td>
          <td>{{ order.欠交日期 }}</td>
          <td>{{ order.认领摄影组 }}</td>
          <td>{{ order.状态 }}</td>
          <td>
            <div v-if="order.关联素材" class="footage-list">
              <span data-testid="linked-footage">
                {{ order.关联素材.文件名 }} · {{ order.关联素材.摄影组 }}／{{ order.关联素材.摄影师 }}
              </span>
            </div>
            <div v-else class="footage-list">
              <span class="muted">未关联片段</span>
              <button
                v-for="item in order.候选素材 ?? []"
                :key="item.素材编号"
                class="link"
                type="button"
                :data-testid="`order-${order.id}-link-${item.素材编号}`"
                @click="link(order, item.素材编号)"
              >
                关联 {{ item.文件名 }}（素材 {{ item.素材编号 }}）
              </button>
            </div>
          </td>
          <td data-testid="order-result">{{ order.签收结果 || '—' }}</td>
          <td class="row-actions">
            <button
              v-if="order.状态 !== '已完结'"
              class="link"
              type="button"
              :data-testid="`order-${order.id}-signoff`"
              @click="sign(order)"
            >
              签收这段交付
            </button>
            <button
              class="link"
              type="button"
              :data-testid="`order-${order.id}-review`"
              @click="review(order)"
            >
              核对工单
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td colspan="9" class="empty-state">还没有补交工单，可先在上方开单或到摄影录像认领缺片</td>
        </tr>
      </tbody>
    </table></div>

    <section v-if="selected" class="order-detail" data-testid="order-detail">
      <header class="page-head">
        <div>
          <h2>{{ selected.工单编号 }} · {{ selected.婚礼环节 }}／{{ selected.必交镜头 }}</h2>
          <p class="page-desc">核对签收的是谁的片段，以及同一环节另一份上传还有什么用途。</p>
        </div>
        <button class="btn ghost" type="button" @click="selected = null">关闭详情</button>
      </header>
      <dl class="detail-grid">
        <div>
          <dt>签收素材</dt>
          <dd data-testid="detail-signoff-footage">
            {{ selected.签收素材编号 ? `素材 ${selected.签收素材编号}` : '尚未签收' }}
          </dd>
        </div>
        <div>
          <dt>片段归属</dt>
          <dd data-testid="detail-signoff-owner">
            {{ selected.关联素材 ? `${selected.关联素材.摄影组}／${selected.关联素材.摄影师}` : '—' }}
          </dd>
        </div>
        <div>
          <dt>工单状态</dt>
          <dd data-testid="detail-status">{{ selected.状态 }} / {{ selected.签收结果 || '—' }}</dd>
        </div>
        <div>
          <dt>验收标准</dt>
          <dd>{{ selected.要求?.验收标准 || '—' }}</dd>
        </div>
      </dl>
      <h4>另一份上传还有什么用途</h4>
      <ul class="upload-list" data-testid="other-uploads">
        <li v-for="item in selected.其他上传 ?? []" :key="item.素材编号">
          素材 {{ item.素材编号 }} · {{ item.文件名 }} · {{ item.婚礼环节 }}／{{ item.对应镜头 }}
          · {{ item.摄影组 }} —— {{ item.可用于 || item.用途 }}
        </li>
        <li v-if="!(selected.其他上传 ?? []).length" class="muted">没有其他待处理上传</li>
      </ul>
    </section>

    <footer class="page-foot">
      <span>共 {{ rows.length }} 张补交工单</span>
      <span v-if="message" :class="['flow-message', messageOk ? 'ok-text' : 'error-text']" data-testid="flow-message">
        {{ message }}
      </span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  linkFootage,
  listGroups,
  listOrders,
  listRequirements,
  openOrder,
  reviewOrder,
  signOff,
} from '@/api/delivery-service'
import type { OrderRow, PhotoGroup, RequirementRow } from '@/api/delivery-service'

const rows = ref<OrderRow[]>([])
const requirements = ref<RequirementRow[]>([])
const groups = ref<PhotoGroup[]>([])
const segments = ref<string[]>([])
const statuses = ['待补交', '待签收', '已完结']
const selected = ref<OrderRow | null>(null)
const filters = reactive<Record<string, string>>({ 婚礼环节: '', 状态: '' })
const openGroup = ref('主摄组')
const message = ref('')
const messageOk = ref(true)

const stats = computed(() => [
  { label: '补交工单', value: rows.value.length },
  { label: '待签收', value: rows.value.filter((order) => order.状态 === '待签收').length },
  { label: '已完结', value: rows.value.filter((order) => order.状态 === '已完结').length },
])

const missingRequirements = computed(() =>
  requirements.value.filter((row) => row.缺片 && !row.工单编号),
)

function report(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function reload() {
  try {
    const query: Record<string, string> = {}
    if (filters.婚礼环节) query.婚礼环节 = filters.婚礼环节
    if (filters.状态) query.状态 = filters.状态
    const [orders, pending] = await Promise.all([
      listOrders(query),
      listRequirements('post_wedding', { 排序: 'asc', size: '200' }),
    ])
    rows.value = orders
    requirements.value = pending
    segments.value = [...new Set(pending.map((row) => row.婚礼环节))]
    if (selected.value) {
      selected.value = orders.find((order) => order.id === selected.value?.id) ?? null
    }
  } catch (error) {
    report(false, error instanceof Error ? error.message : '补交工单读取失败')
  }
}

async function openFor(requirementId: number) {
  try {
    const result = await openOrder(requirementId, openGroup.value)
    report(result.ok, result.message)
    await reload()
  } catch (error) {
    report(false, error instanceof Error ? error.message : '开单失败')
  }
}

async function link(order: OrderRow, footageId: number) {
  try {
    const result = await linkFootage(Number(order.id), footageId)
    report(result.ok, result.message)
    await reload()
  } catch (error) {
    report(false, error instanceof Error ? error.message : '关联片段失败')
  }
}

async function sign(order: OrderRow) {
  try {
    const result = await signOff(Number(order.id), order.关联素材编号 ?? null)
    report(result.ok, result.message)
    await reload()
    await review(order)
  } catch (error) {
    report(false, error instanceof Error ? error.message : '签收失败')
  }
}

async function review(order: OrderRow) {
  try {
    const result = await reviewOrder(Number(order.id))
    report(result.ok, result.message)
    selected.value = (result.entry as OrderRow | null) ?? null
    await reload()
  } catch (error) {
    report(false, error instanceof Error ? error.message : '核对工单失败')
  }
}

onMounted(async () => {
  try {
    groups.value = await listGroups()
    const authorized = groups.value.find((group) => group.授权状态 === '已授权')
    if (authorized) openGroup.value = authorized.摄影组
    await reload()
  } catch (error) {
    report(false, error instanceof Error ? error.message : '善后收尾读取失败')
  }
})
</script>
