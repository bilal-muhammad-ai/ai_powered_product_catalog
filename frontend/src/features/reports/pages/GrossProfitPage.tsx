import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import {
  Button,
  DataGrid,
  ErrorNote,
  Field,
  LoadingState,
  PageHeader,
  Pagination,
  SlideOver,
  type DataGridColumn,
} from "../../../components/ui"
import { Statement } from "../components/Statement"
import { formatPkr, formatQty, orderStatusLabel } from "../../orders/logic"
import {
  getGrossProfitOrder,
  getGrossProfitSummary,
  listGrossProfitOrders,
  type GrossProfitOrder,
  type GrossProfitOrderDetail,
  type GrossProfitSummary,
} from "../api"

type Direction = "asc" | "desc"
type Preset = "today" | "yesterday" | "last7" | "last30" | "thisMonth" | "lastMonth" | "custom"

const presets: { id: Preset; label: string }[] = [
  { id: "today", label: "Today" },
  { id: "yesterday", label: "Yesterday" },
  { id: "last7", label: "Last 7 Days" },
  { id: "last30", label: "Last 30 Days" },
  { id: "thisMonth", label: "This Month" },
  { id: "lastMonth", label: "Last Month" },
  { id: "custom", label: "Custom Date Range" },
]

const pageSize = 20

function isoDate(value: Date) {
  const month = String(value.getMonth() + 1).padStart(2, "0")
  const day = String(value.getDate()).padStart(2, "0")
  return `${value.getFullYear()}-${month}-${day}`
}

function shiftDays(date: Date, days: number) {
  const next = new Date(date)
  next.setDate(next.getDate() + days)
  return next
}

function rangeFor(preset: Exclude<Preset, "custom">, today = new Date()) {
  const end = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  if (preset === "today") return { from: isoDate(end), to: isoDate(end) }
  if (preset === "yesterday") {
    const day = shiftDays(end, -1)
    return { from: isoDate(day), to: isoDate(day) }
  }
  if (preset === "last7") return { from: isoDate(shiftDays(end, -6)), to: isoDate(end) }
  if (preset === "last30") return { from: isoDate(shiftDays(end, -29)), to: isoDate(end) }
  if (preset === "thisMonth") {
    return {
      from: isoDate(new Date(end.getFullYear(), end.getMonth(), 1)),
      to: isoDate(new Date(end.getFullYear(), end.getMonth() + 1, 0)),
    }
  }
  return {
    from: isoDate(new Date(end.getFullYear(), end.getMonth() - 1, 1)),
    to: isoDate(new Date(end.getFullYear(), end.getMonth(), 0)),
  }
}

function formatMargin(value: string) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) return "—"
  return `${new Intl.NumberFormat("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(amount)}%`
}

function parseIsoDate(value: string) {
  const [year, month, day] = value.split("-").map(Number)
  return new Date(year, month - 1, day)
}

function formatPeriod(from: string, to: string) {
  const short = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" })
  const start = short.format(parseIsoDate(from))
  if (from === to) return start
  return `${start} – ${short.format(parseIsoDate(to))}`
}

function toggleSort(current: string, direction: Direction, next: string): { sort: string; direction: Direction } {
  if (current === next) return { sort: current, direction: direction === "asc" ? "desc" : "asc" }
  return { sort: next, direction: "asc" }
}

export function GrossProfitPage() {
  const initial = rangeFor("thisMonth")
  const [preset, setPreset] = useState<Preset>("thisMonth")
  const [draftFrom, setDraftFrom] = useState(initial.from)
  const [draftTo, setDraftTo] = useState(initial.to)
  const [dateFrom, setDateFrom] = useState(initial.from)
  const [dateTo, setDateTo] = useState(initial.to)
  const [summary, setSummary] = useState<GrossProfitSummary | null>(null)
  const [summaryLoading, setSummaryLoading] = useState(true)
  const [orderSort, setOrderSort] = useState("order_date")
  const [orderDirection, setOrderDirection] = useState<Direction>("asc")
  const [page, setPage] = useState(1)
  const [orders, setOrders] = useState<GrossProfitOrder[]>([])
  const [orderTotal, setOrderTotal] = useState(0)
  const [tableLoading, setTableLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [openOrderId, setOpenOrderId] = useState<string | null>(null)
  const [detail, setDetail] = useState<GrossProfitOrderDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setSummaryLoading(true)
    getGrossProfitSummary(dateFrom, dateTo)
      .then((result) => {
        if (!active) return
        setSummary(result)
        setError(null)
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message)
      })
      .finally(() => {
        if (active) setSummaryLoading(false)
      })
    return () => {
      active = false
    }
  }, [dateFrom, dateTo])

  useEffect(() => {
    let active = true
    setTableLoading(true)
    listGrossProfitOrders({
      date_from: dateFrom,
      date_to: dateTo,
      page: String(page),
      page_size: String(pageSize),
      sort: orderSort,
      direction: orderDirection,
    })
      .then((result) => {
        if (!active) return
        setOrders(result.items)
        setOrderTotal(result.total)
        setError(null)
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message)
      })
      .finally(() => {
        if (active) setTableLoading(false)
      })
    return () => {
      active = false
    }
  }, [dateFrom, dateTo, page, orderSort, orderDirection])

  useEffect(() => {
    if (!openOrderId) return
    let active = true
    setDetailLoading(true)
    setDetail(null)
    setDetailError(null)
    getGrossProfitOrder(openOrderId)
      .then((result) => {
        if (active) setDetail(result)
      })
      .catch((reason: Error) => {
        if (active) setDetailError(reason.message)
      })
      .finally(() => {
        if (active) setDetailLoading(false)
      })
    return () => {
      active = false
    }
  }, [openOrderId])

  function selectPreset(next: Preset) {
    setPreset(next)
    setPage(1)
    setError(null)
    if (next === "custom") return
    const range = rangeFor(next)
    setDraftFrom(range.from)
    setDraftTo(range.to)
    setDateFrom(range.from)
    setDateTo(range.to)
  }

  function changeCustom(which: "from" | "to", value: string) {
    const from = which === "from" ? value : draftFrom
    const to = which === "to" ? value : draftTo
    if (which === "from") setDraftFrom(value)
    else setDraftTo(value)
    if (!from || !to) {
      setError("Choose a start date and an end date.")
      return
    }
    if (from > to) {
      setError("The start date must be on or before the end date.")
      return
    }
    setError(null)
    setPage(1)
    setDateFrom(from)
    setDateTo(to)
  }

  const profit = summary?.profitability
  const ledger = summary?.ledger

  const orderColumns: DataGridColumn<GrossProfitOrder>[] = [
    { key: "order", header: "Order", sortKey: "order_number", render: (row) => row.order_number },
    { key: "date", header: "Order date", sortKey: "order_date", render: (row) => row.order_date },
    { key: "gross", header: "Gross sales", sortKey: "gross_sales", render: (row) => formatPkr(row.gross_sales) },
    { key: "item", header: "Item discounts", sortKey: "item_discounts", render: (row) => formatPkr(row.item_discounts) },
    { key: "orderDiscount", header: "Order discounts", sortKey: "order_discounts", render: (row) => formatPkr(row.order_discounts) },
    { key: "net", header: "Net sales", sortKey: "net_sales", render: (row) => formatPkr(row.net_sales) },
    { key: "cogs", header: "COGS", sortKey: "cogs", render: (row) => formatPkr(row.cogs) },
    { key: "profit", header: "Gross profit", sortKey: "gross_profit", render: (row) => formatPkr(row.gross_profit) },
  ]

  return (
    <div>
      <PageHeader
        title="Gross profit"
        lede="Profitability for confirmed sales, kept separate from what customers still owe."
      />
      <ErrorNote message={error} />
      <div className="mb-6 flex flex-wrap gap-2">
        {presets.map((item) => (
          <Button key={item.id} type="button" variant={preset === item.id ? "primary" : "ghost"} onClick={() => selectPreset(item.id)}>
            {item.label}
          </Button>
        ))}
      </div>
      {preset === "custom" ? (
        <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:max-w-xl">
          <Field label="From">
            <input className="field" type="date" value={draftFrom} onChange={(event) => changeCustom("from", event.target.value)} />
          </Field>
          <Field label="To">
            <input className="field" type="date" value={draftTo} onChange={(event) => changeCustom("to", event.target.value)} />
          </Field>
        </div>
      ) : null}

      <div className="mb-8 grid gap-6">
        {summaryLoading ? (
          <LoadingState label="Loading report…" />
        ) : profit && ledger ? (
          <>
            <Statement
              title="Profit & loss"
              period={formatPeriod(dateFrom, dateTo)}
              rows={[
                { label: "Total item sales", amount: profit.gross_sales },
                { label: "Item discounts", amount: profit.item_discounts, deduction: true },
                { label: "Order discounts", amount: profit.order_discounts, deduction: true },
                { label: "Net sales", amount: profit.net_sales, emphasis: true },
                { label: "Cost of goods sold", amount: profit.cogs, deduction: true },
                { label: "Gross profit", amount: profit.gross_profit, emphasis: true },
              ]}
              result={{
                label: "Gross profit margin",
                value: formatMargin(profit.gross_profit_margin),
                tone: Number(profit.gross_profit_margin) < 0 ? "negative" : "positive",
              }}
              note="This is gross profit, not net profit after operating expenses."
            />
            <Statement
              title="Customer ledger"
              period={formatPeriod(dateFrom, dateTo)}
              rows={[
                { label: "Total credit sales", amount: ledger.total_credit_sales },
                { label: "Ledger payments received", amount: ledger.ledger_payments_received },
                { label: "Outstanding ledger", amount: ledger.outstanding_ledger, emphasis: true },
              ]}
              note="These amounts are the current balances of orders in the selected period. They are not subtracted from gross profit."
            />
          </>
        ) : null}
      </div>

      <DataGrid
        rows={orders}
        columns={orderColumns}
        sort={orderSort}
        direction={orderDirection}
        onSort={(next) => {
          const updated = toggleSort(orderSort, orderDirection, next)
          setOrderSort(updated.sort)
          setOrderDirection(updated.direction)
          setPage(1)
        }}
        onRow={(row) => setOpenOrderId(row.id)}
        loading={tableLoading}
        loadingLabel="Loading sales orders…"
        emptyTitle="No sales in this range"
        emptyDetail="Confirmed and completed orders in the selected dates will appear here."
      />
      <Pagination page={page} pageSize={pageSize} total={orderTotal} noun="orders" onPage={setPage} />

      {openOrderId ? (
        <SlideOver title={detail?.order_number ?? "Order"} onClose={() => setOpenOrderId(null)}>
          {detailLoading ? <LoadingState label="Loading order…" /> : null}
          <ErrorNote message={detailError} />
          {detail ? (
            <div className="space-y-5 text-sm">
              <p className="text-stone-600">
                {orderStatusLabel(detail.status)}
                {detail.customer_name ? ` · ${detail.customer_name}` : ""}
                {detail.status === "CANCELLED" ? ". Cancelled orders are left out of the profitability totals." : ""}
              </p>
              <dl className="grid grid-cols-2 gap-3">
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Gross sales</dt>
                  <dd className="mt-1">{formatPkr(detail.gross_sales)}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Item discounts</dt>
                  <dd className="mt-1">{formatPkr(detail.item_discounts)}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Order discount</dt>
                  <dd className="mt-1">{formatPkr(detail.order_discounts)}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Net sales</dt>
                  <dd className="mt-1">{formatPkr(detail.net_sales)}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">COGS</dt>
                  <dd className="mt-1">{formatPkr(detail.cogs)}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Gross profit</dt>
                  <dd className="mt-1 font-medium">{formatPkr(detail.gross_profit)}</dd>
                </div>
              </dl>
              <p className="text-stone-600">Margin {formatMargin(detail.gross_profit_margin)}. Amount paid is not subtracted from gross profit.</p>
              <div>
                <h3 className="font-display text-lg text-ink">Ledger</h3>
                {detail.ledger ? (
                  <dl className="mt-2 grid grid-cols-2 gap-3">
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Order amount</dt>
                      <dd className="mt-1">{formatPkr(detail.ledger.order_amount)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Amount paid</dt>
                      <dd className="mt-1">{formatPkr(detail.ledger.amount_paid)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Outstanding</dt>
                      <dd className="mt-1">{formatPkr(detail.ledger.outstanding_amount)}</dd>
                    </div>
                  </dl>
                ) : (
                  <p className="mt-2 text-stone-600">This order is not on a customer ledger.</p>
                )}
              </div>
              <div>
                <h3 className="font-display text-lg text-ink">Lines</h3>
                <ul className="mt-2 space-y-2">
                  {detail.lines.map((line) => (
                    <li key={line.id} className="rounded-lg border border-line px-3 py-2">
                      <p className="font-medium">{line.product_name}</p>
                      <p className="text-stone-500">
                        {line.sku ? `${line.sku} · ` : ""}
                        {formatQty(line.quantity)} {line.unit_name}
                      </p>
                      <p>
                        {formatPkr(line.total)}
                        <span className="text-stone-500"> after {formatPkr(line.discount_amount)} item discount</span>
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="font-display text-lg text-ink">Inventory cost</h3>
                {detail.cost_lines.length === 0 ? (
                  <p className="mt-2 text-stone-600">No stock issue is linked to this order.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {detail.cost_lines.map((line) => (
                      <li key={line.id} className="rounded-lg border border-line px-3 py-2">
                        <p className="font-medium">{line.product_name}</p>
                        <p className="text-stone-500">
                          {formatQty(line.quantity)} at {formatPkr(line.unit_cost)}
                        </p>
                        <p>{formatPkr(line.total_cost)}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <Link className="inline-flex font-medium text-ink underline-offset-2 hover:underline" to={`/orders/${detail.id}`}>
                Open order
              </Link>
            </div>
          ) : null}
        </SlideOver>
      ) : null}
    </div>
  )
}
