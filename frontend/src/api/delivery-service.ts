/** 成片补交前后的共享类型与请求。 */
import type { EntryRow } from '@/data/types'
import { request } from '@/api/client'

export type FootageItem = {
  素材编号: number
  文件名: string
  婚礼编号: string
  婚礼环节: string
  对应镜头: string
  摄影师: string
  摄影组: string
  上传时间: string
  素材合格: boolean
  核验状态: string
  用途: string
  关联工单: string
  签收状态: string
  可用于?: string
}

export type RequirementRow = EntryRow & {
  婚礼编号: string
  婚礼环节: string
  必交镜头: string
  交片时段: string
  欠交日期: string
  验收标准: string
  签收状态: string
  签收人: string
  签收素材编号: number | null
  签收时间: string
  签收摄影组?: string
  签收摄影师?: string
  缺片: boolean
  可认领: boolean
  可补交: boolean
  补交状态: string
  可用素材: FootageItem[]
  不合格素材: FootageItem[]
  工单编号: string
  工单状态: string
}

export type OrderRow = {
  id: number
  工单编号: string
  婚礼编号: string
  婚礼环节: string
  必交镜头: string
  交片时段: string
  欠交日期: string
  要求编号: number
  认领摄影组: string
  关联素材编号: number | null
  状态: string
  签收素材编号: number | null
  签收状态: string
  签收结果: string
  备注: string
  创建时间: string
  更新时间: string
  要求: RequirementRow | null
  关联素材: FootageItem | null
  候选素材?: FootageItem[]
  其他上传?: FootageItem[]
}

export type PhotoGroup = {
  id: number
  摄影组: string
  授权状态: string
  成员: string
  说明: string
}

export type FlowResult = {
  ok: boolean
  message: string
  entry: EntryRow | null
}

type FlowPage = {
  items: unknown[]
  total: number
  page: number
  size: number
}

async function readFlow(response: Response): Promise<FlowResult> {
  const payload = await response.json()
  return {
    ok: Boolean(payload.ok),
    message: String(payload.message ?? ''),
    entry: (payload.entry ?? null) as EntryRow | null,
  }
}

async function readPage<T>(response: Response, fallback: string): Promise<T[]> {
  if (!response.ok) throw new Error(fallback)
  const payload = (await response.json()) as FlowPage
  return payload.items as T[]
}

export async function listRequirements(
  key: 'photo_video' | 'post_wedding',
  filters: Record<string, string>,
): Promise<RequirementRow[]> {
  const query = new URLSearchParams(filters)
  if (!query.has('size')) query.set('size', '200')
  return await readPage<RequirementRow>(
    await request(`/api/${key}/delivery-requirements?${query}`),
    '成片交付清单读取失败',
  )
}

export async function listFootage(filters: Record<string, string> = {}): Promise<FootageItem[]> {
  const query = new URLSearchParams(filters)
  return await readPage<FootageItem>(
    await request(`/api/photo_video/footage?${query}`),
    '实际素材读取失败',
  )
}

export async function listGroups(): Promise<PhotoGroup[]> {
  return await readPage<PhotoGroup>(await request('/api/photo_video/groups'), '授权摄影组读取失败')
}

export async function listOrders(filters: Record<string, string> = {}): Promise<OrderRow[]> {
  const query = new URLSearchParams(filters)
  return await readPage<OrderRow>(
    await request(`/api/post_wedding/orders?${query}`),
    '补交工单读取失败',
  )
}

export async function claimFootage(
  requirementId: number,
  footageId: number,
  group: string,
): Promise<FlowResult> {
  const query = new URLSearchParams({ '素材编号': String(footageId), '摄影组': group })
  const response = await request(
    `/api/photo_video/delivery-requirements/${requirementId}/claim?${query}`,
    { method: 'POST', body: '{}' },
  )
  return await readFlow(response)
}

export async function openOrder(
  requirementId: number,
  group: string,
  remark = '',
): Promise<FlowResult> {
  const query = new URLSearchParams({ '要求编号': String(requirementId), '摄影组': group, remark })
  const response = await request(`/api/post_wedding/orders?${query}`, {
    method: 'POST',
    body: '{}',
  })
  return await readFlow(response)
}

export async function linkFootage(orderId: number, footageId: number): Promise<FlowResult> {
  const query = new URLSearchParams({ '素材编号': String(footageId) })
  const response = await request(`/api/post_wedding/orders/${orderId}/link?${query}`, {
    method: 'POST',
    body: '{}',
  })
  return await readFlow(response)
}

export async function signOff(
  orderId: number,
  footageId: number | null,
  signer = '新人',
): Promise<FlowResult> {
  const query = new URLSearchParams({ '签收人': signer })
  if (footageId != null) query.set('素材编号', String(footageId))
  const response = await request(`/api/post_wedding/orders/${orderId}/signoff?${query}`, {
    method: 'POST',
    body: '{}',
  })
  return await readFlow(response)
}

export async function reviewOrder(orderId: number): Promise<FlowResult> {
  const response = await request(`/api/post_wedding/orders/${orderId}/review`, {
    method: 'POST',
    body: '{}',
  })
  return await readFlow(response)
}
