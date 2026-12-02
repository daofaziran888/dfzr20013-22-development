<template>
  <section class="page" data-module="photo_video" data-flow="supplement-claim">
    <header class="page-head">
      <div>
        <h2>成片补交检索</h2>
        <p class="page-desc">
          按婚礼环节和约定交片时段筛选必交镜头，按欠交日期排序；同名文件不能跨环节互补，
          只有获授权的摄影组能认领补交。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="flow-reset" type="button" @click="resetFilters">重置条件</button>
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
        <span>约定交片时段</span>
        <select v-model="filters.交片时段" data-testid="filter-slot">
          <option value="">全部时段</option>
          <option v-for="slot in slots" :key="slot" :value="slot">{{ slot }}</option>
        </select>
      </label>
      <label class="filter-item">
        <span>排序</span>
        <select v-model="filters.排序" data-testid="filter-sort">
          <option value="asc">欠交日期（最早在前）</option>
          <option value="desc">欠交日期（最晚在前）</option>
        </select>
      </label>
      <label class="filter-item filter-check">
        <span>只看缺片</span>
        <input v-model="filters.缺片" data-testid="filter-missing" type="checkbox" />
      </label>
      <label class="filter-item">
        <span>认领摄影组</span>
        <select v-model="claimGroup" data-testid="filter-group">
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

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <div class="table-scroll"><table class="data-table delivery-table">
      <thead>
        <tr>
          <th>婚礼环节</th>
          <th>必交镜头</th>
          <th>约定交片时段</th>
          <th>欠交日期</th>
          <th>缺片</th>
          <th>补交状态</th>
          <th>合格素材</th>
          <th>工单</th>
          <th>认领</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in rows"
          :key="String(row.id)"
          :data-testid="`req-${row.id}`"
          :data-segment="row.婚礼环节"
          :data-missing="String(row.缺片)"
        >
          <td>{{ row.婚礼环节 }}</td>
          <td>{{ row.必交镜头 }}</td>
          <td>{{ row.交片时段 }}</td>
          <td>{{ row.欠交日期 }}</td>
          <td>
            <span :class="['pill', row.缺片 ? 'pill-warn' : 'pill-ok']">
              {{ row.缺片 ? '缺片' : '不欠片' }}
            </span>
          </td>
          <td>{{ row.补交状态 }}</td>
          <td>
            <div v-if="row.可用素材.length" class="footage-list">
              <button
                v-for="item in row.可用素材"
                :key="item.素材编号"
                class="link footage-link"
                type="button"
                :data-testid="`req-${row.id}-footage-${item.素材编号}`"
                @click="claim(row, item)"
              >
                {{ item.文件名 }} · {{ item.摄影组 }} · {{ item.签收状态 }}
              </button>
            </div>
            <span v-else class="muted">暂无合格素材</span>
            <p v-if="row.不合格素材.length" class="muted small">
              另有 {{ row.不合格素材.length }} 份不合格上传不可用
            </p>
          </td>
          <td>{{ row.工单编号 || '—' }}</td>
          <td>
            <button
              v-if="row.可认领"
              class="link"
              type="button"
              :data-testid="`claim-${row.id}`"
              @click="claimFirst(row)"
            >
              由{{ claimGroup }}认领
            </button>
            <span v-else class="muted">{{ row.签收状态 === '已签收' ? '已签收锁定' : '已在处理' }}</span>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td colspan="9" class="empty-state">没有符合条件的必交镜头，换个环节或时段再查</td>
        </tr>
      </tbody>
    </table></div>

    <footer class="page-foot">
      <span>共 {{ rows.length }} 条必交镜头</span>
      <span v-if="message" :class="['flow-message', messageOk ? 'ok-text' : 'error-text']" data-testid="flow-message">
        {{ message }}
      </span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { claimFootage, listGroups, listRequirements } from '@/api/delivery-service'
import type { FootageItem, PhotoGroup, RequirementRow } from '@/api/delivery-service'

const rows = ref<RequirementRow[]>([])
const groups = ref<PhotoGroup[]>([])
const segments = ref<string[]>([])
const slots = ref<string[]>([])
const filters = reactive<Record<string, string>>({
  婚礼环节: '',
  交片时段: '',
  排序: 'asc',
  缺片: '',
})
const claimGroup = ref('主摄组')
const message = ref('')
const messageOk = ref(true)

const stats = computed(() => [
  { label: '必交镜头', value: rows.value.length },
  { label: '缺片数', value: rows.value.filter((row) => row.缺片).length },
  { label: '待认领', value: rows.value.filter((row) => row.可认领).length },
])

const statusSummary = computed(() => {
  const counts = new Map<string, number>()
  for (const row of rows.value) {
    counts.set(row.补交状态, (counts.get(row.补交状态) ?? 0) + 1)
  }
  return [...counts.entries()].map(([status, count]) => ({ status, count }))
})

function queryFilters(): Record<string, string> {
  const query: Record<string, string> = { 排序: filters.排序 || 'asc', size: '200' }
  if (filters.婚礼环节) query.婚礼环节 = filters.婚礼环节
  if (filters.交片时段) query.交片时段 = filters.交片时段
  if (filters.缺片) query.缺片 = 'true'
  return query
}

function report(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function reload() {
  message.value = ''
  try {
    rows.value = await listRequirements('photo_video', queryFilters())
  } catch (error) {
    report(false, error instanceof Error ? error.message : '成片交付清单读取失败')
  }
}

function resetFilters() {
  filters.婚礼环节 = ''
  filters.交片时段 = ''
  filters.排序 = 'asc'
  filters.缺片 = ''
  void reload()
}

async function claim(row: RequirementRow, item: FootageItem) {
  await submitClaim(row, item.素材编号)
}

async function claimFirst(row: RequirementRow) {
  const candidate = row.可用素材[0]
  if (!candidate) {
    report(false, `「${row.婚礼环节}／${row.必交镜头}」没有合格素材可认领，仍需继续催交`)
    return
  }
  await submitClaim(row, candidate.素材编号)
}

async function submitClaim(row: RequirementRow, footageId: number) {
  try {
    const result = await claimFootage(Number(row.id), footageId, claimGroup.value)
    report(result.ok, result.message)
    await reload()
  } catch (error) {
    report(false, error instanceof Error ? error.message : '认领失败')
  }
}

onMounted(async () => {
  try {
    groups.value = await listGroups()
    const authorized = groups.value.find((item) => item.授权状态 === '已授权')
    if (authorized) claimGroup.value = authorized.摄影组
    rows.value = await listRequirements('photo_video', { 排序: 'asc', size: '200' })
    segments.value = [...new Set(rows.value.map((row) => row.婚礼环节))]
    slots.value = [...new Set(rows.value.map((row) => row.交片时段))]
  } catch (error) {
    report(false, error instanceof Error ? error.message : '成片补交数据读取失败')
  }
})
</script>
