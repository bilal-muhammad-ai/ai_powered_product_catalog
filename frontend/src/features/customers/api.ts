import { api } from "../../api/client"

export type Customer = {
  id: string
  name: string
  phone: string | null
  address: string | null
  is_active: boolean
  outstanding_balance: string
  created_at: string
  updated_at: string
}

export type CustomerPage = {
  items: Customer[]
  total: number
  page: number
  page_size: number
  outstanding_total: string
}

export type LedgerStatus = "unpaid" | "partially_paid" | "paid"

export type CustomerLedger = {
  id: string
  customer_id: string
  order_id: string
  order_number: string
  order_date: string
  order_amount: string
  amount_paid: string
  remaining_balance: string
  status: LedgerStatus
  created_at: string
  updated_at: string
}

export type PendingLedger = CustomerLedger & {
  customer_name: string
  customer_phone: string | null
}

export type PendingLedgerPage = {
  items: PendingLedger[]
  total: number
  page: number
  page_size: number
  order_amount_total: string
  amount_paid_total: string
  remaining_total: string
}

export type CustomerLedgerList = {
  items: CustomerLedger[]
  outstanding_balance: string
  unpaid_count: number
  partially_paid_count: number
  paid_count: number
}

export type AvailableOrder = {
  id: string
  order_number: string
  order_date: string
  grand_total: string
  payable_total: string
  status: string
}

export type CustomerBody = {
  name: string
  phone?: string | null
  address?: string | null
  is_active?: boolean
}

function query(params: Record<string, string | undefined>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  const text = search.toString()
  return text ? `?${text}` : ""
}

export function listPendingLedgers(params: Record<string, string | undefined>) {
  return api<PendingLedgerPage>(`/api/v1/customers/pending-ledgers${query(params)}`)
}

export function listCustomers(params: Record<string, string | undefined>) {
  return api<CustomerPage>(`/api/v1/customers${query(params)}`)
}

export function getCustomer(customerId: string) {
  return api<Customer>(`/api/v1/customers/${customerId}`)
}

export function createCustomer(body: CustomerBody) {
  return api<Customer>("/api/v1/customers", { method: "POST", body: JSON.stringify(body) })
}

export function updateCustomer(customerId: string, body: CustomerBody) {
  return api<Customer>(`/api/v1/customers/${customerId}`, { method: "PUT", body: JSON.stringify(body) })
}

export function listCustomerLedger(customerId: string) {
  return api<CustomerLedgerList>(`/api/v1/customers/${customerId}/ledger`)
}

export function listAvailableOrders(customerId: string) {
  return api<AvailableOrder[]>(`/api/v1/customers/${customerId}/ledger/orders-available`)
}

export function addOrderToLedger(customerId: string, orderId: string, amountPaid = "0") {
  return api<CustomerLedger>(`/api/v1/customers/${customerId}/ledger/orders`, {
    method: "POST",
    body: JSON.stringify({ order_id: orderId, amount_paid: amountPaid }),
  })
}

export function payLedger(customerId: string, ledgerId: string, amount: string) {
  return api<CustomerLedger>(`/api/v1/customers/${customerId}/ledger/${ledgerId}/payments`, {
    method: "POST",
    body: JSON.stringify({ amount }),
  })
}

export function payAccount(customerId: string, amount: string) {
  return api<Customer>(`/api/v1/customers/${customerId}/ledger/payments`, {
    method: "POST",
    body: JSON.stringify({ amount }),
  })
}
