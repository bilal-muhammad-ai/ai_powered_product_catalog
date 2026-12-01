import { api } from "../../api/client"

export type Profitability = {
  gross_sales: string
  item_discounts: string
  order_discounts: string
  net_sales: string
  cogs: string
  gross_profit: string
  gross_profit_margin: string
}

export type LedgerSummary = {
  total_credit_sales: string
  ledger_payments_received: string
  outstanding_ledger: string
}

export type GrossProfitSummary = {
  date_from: string
  date_to: string
  profitability: Profitability
  ledger: LedgerSummary
}

export type GrossProfitOrder = {
  id: string
  order_number: string
  order_date: string
  gross_sales: string
  item_discounts: string
  order_discounts: string
  net_sales: string
  cogs: string
  gross_profit: string
}

export type GrossProfitOrderPage = {
  items: GrossProfitOrder[]
  total: number
  page: number
  page_size: number
}

export type GrossProfitLine = {
  id: string
  product_name: string
  sku: string
  unit_name: string
  quantity: string
  unit_price: string
  discount_amount: string
  subtotal: string
  total: string
}

export type GrossProfitCostLine = {
  id: string
  product_name: string
  sku: string | null
  quantity: string
  unit_cost: string
  total_cost: string
}

export type GrossProfitLedger = {
  order_amount: string
  amount_paid: string
  outstanding_amount: string
  status: string
}

export type GrossProfitOrderDetail = GrossProfitOrder & {
  status: string
  customer_id: string | null
  customer_name: string | null
  gross_profit_margin: string
  lines: GrossProfitLine[]
  cost_lines: GrossProfitCostLine[]
  ledger: GrossProfitLedger | null
}

export type LedgerView = "credit" | "payments" | "outstanding"

export type LedgerDetail = {
  id: string
  customer_id: string
  customer_name: string
  order_id: string
  order_number: string
  order_date: string
  order_amount: string
  amount_paid: string
  outstanding_amount: string
}

export type LedgerDetailPage = {
  items: LedgerDetail[]
  total: number
  page: number
  page_size: number
  view: LedgerView
  amount_total: string
}

function query(params: Record<string, string | undefined>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  const text = search.toString()
  return text ? `?${text}` : ""
}

export function getGrossProfitSummary(dateFrom: string, dateTo: string) {
  return api<GrossProfitSummary>(`/api/v1/reports/gross-profit/summary${query({ date_from: dateFrom, date_to: dateTo })}`)
}

export function listGrossProfitOrders(params: Record<string, string | undefined>) {
  return api<GrossProfitOrderPage>(`/api/v1/reports/gross-profit/orders${query(params)}`)
}

export function getGrossProfitOrder(orderId: string) {
  return api<GrossProfitOrderDetail>(`/api/v1/reports/gross-profit/orders/${orderId}`)
}

export function listLedgerDetails(params: Record<string, string | undefined>) {
  return api<LedgerDetailPage>(`/api/v1/reports/gross-profit/ledger-details${query(params)}`)
}
