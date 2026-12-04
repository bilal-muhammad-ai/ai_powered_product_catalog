import { api } from "../../api/client"
import type { Page } from "../../api/types"

export type DeliveryPaymentStatus = "UNPAID" | "PARTIALLY_PAID" | "PAID"

export type DeliveryCalcItem = {
  product_id: string
  product_name: string | null
  quantity: string
  unit_id: string
  unit_symbol: string | null
  delivery_fee_per_unit: string | null
  total_delivery_fee: string
  included: boolean
  reason: string | null
}

export type DeliveryCalculation = {
  items: DeliveryCalcItem[]
  total_delivery_fee: string
  excluded_items: DeliveryCalcItem[]
  currency: string
}

export type DeliveryBoy = {
  id: string
  name: string
  phone: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export type DeliveryBoyRow = DeliveryBoy & {
  unpaid_orders: number
  remaining_total: string
}

export type DeliveryBoySummary = {
  unpaid_orders: number
  remaining_total: string
}

export type DeliveryFeeSetting = {
  id: string
  product_id: string
  product_name: string
  big_unit_id: string
  big_unit_name: string
  big_unit_symbol: string
  big_unit_delivery_fee: string
  small_unit_id: string | null
  small_unit_name: string | null
  small_unit_symbol: string | null
  small_unit_delivery_fee: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export type DeliveryOrder = {
  id: string
  order_id: string
  order_number: string
  order_date: string
  customer_name: string | null
  delivery_boy_id: string
  delivery_boy_name: string
  calculated_delivery_fee: string
  final_delivery_fee: string
  is_fee_overridden: boolean
  override_reason: string | null
  amount_paid: string
  outstanding_amount: string
  payment_status: DeliveryPaymentStatus
  calculation_breakdown: DeliveryCalculation | null
  created_at: string
  updated_at: string
}

export type DeliverySave = {
  deliveryBoyId: string
  applyOverride: boolean
  finalDeliveryFee: string
  overrideReason: string | null
  recalculate: boolean
}

function query(params: Record<string, string | undefined>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  const text = search.toString()
  return text ? `?${text}` : ""
}

export function listDeliveryBoys(params: Record<string, string | undefined>) {
  return api<Page<DeliveryBoyRow>>(`/api/v1/delivery/boys${query(params)}`)
}

export function createDeliveryBoy(body: { name: string; phone: string }) {
  return api<DeliveryBoy>("/api/v1/delivery/boys", { method: "POST", body: JSON.stringify(body) })
}

export function updateDeliveryBoy(id: string, body: { name: string; phone: string }) {
  return api<DeliveryBoy>(`/api/v1/delivery/boys/${id}`, { method: "PUT", body: JSON.stringify(body) })
}

export function setDeliveryBoyStatus(id: string, isActive: boolean) {
  return api<DeliveryBoy>(`/api/v1/delivery/boys/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  })
}

export function getDeliveryBoy(id: string) {
  return api<DeliveryBoy>(`/api/v1/delivery/boys/${id}`)
}

export function getDeliveryBoySummary(id: string) {
  return api<DeliveryBoySummary>(`/api/v1/delivery/boys/${id}/summary`)
}

export function listBoyDeliveries(id: string, params: Record<string, string | undefined>) {
  return api<Page<DeliveryOrder>>(`/api/v1/delivery/boys/${id}/orders${query(params)}`)
}

export function listDeliverySettings(params: Record<string, string | undefined>) {
  return api<Page<DeliveryFeeSetting>>(`/api/v1/delivery/settings${query(params)}`)
}

export function createDeliverySetting(body: {
  product_id: string
  big_unit_delivery_fee: string
  small_unit_delivery_fee: string | null
}) {
  return api<DeliveryFeeSetting>("/api/v1/delivery/settings", { method: "POST", body: JSON.stringify(body) })
}

export function updateDeliverySetting(
  id: string,
  body: { big_unit_delivery_fee: string; small_unit_delivery_fee: string | null },
) {
  return api<DeliveryFeeSetting>(`/api/v1/delivery/settings/${id}`, { method: "PUT", body: JSON.stringify(body) })
}

export function setDeliverySettingStatus(id: string, isActive: boolean) {
  return api<DeliveryFeeSetting>(`/api/v1/delivery/settings/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  })
}

export function previewDeliveryFee(items: { product_id: string; quantity: string; unit_id: string }[]) {
  return api<DeliveryCalculation>("/api/v1/delivery/calculate", {
    method: "POST",
    body: JSON.stringify({ order_items: items }),
  })
}

export function assignDelivery(
  orderId: string,
  body: { delivery_boy_id: string; apply_override: boolean; final_delivery_fee?: string; override_reason?: string | null },
) {
  return api<DeliveryOrder>(`/api/v1/delivery/orders/${orderId}`, { method: "PUT", body: JSON.stringify(body) })
}

export function calculateStoredDeliveryFee(orderId: string) {
  return api<DeliveryOrder>(`/api/v1/delivery/orders/${orderId}/calculate-fee`, { method: "POST" })
}

export function recordDeliveryPayment(orderIds: string[], amount: string) {
  return api<{ amount: string; allocations: { order_id: string; order_number: string; applied: string }[] }>(
    "/api/v1/delivery/orders/record-payment",
    { method: "POST", body: JSON.stringify({ order_ids: orderIds, amount }) },
  )
}
