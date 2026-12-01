import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { Button, Card, DataGrid, ErrorNote, Field, PageHeader, Pagination, SearchInput, StatCard, type DataGridColumn } from "../../../components/ui"
import { formatPkr } from "../../orders/logic"
import { listPendingLedgers, type PendingLedger } from "../api"
import { PaymentStatusBadge } from "../components/PaymentStatusBadge"

type StatusFilter = "" | "unpaid" | "partially_paid"

type Filters = {
  q: string
  status: StatusFilter
  dateFrom: string
  dateTo: string
}

const emptyFilters: Filters = { q: "", status: "", dateFrom: "", dateTo: "" }

export function PendingLedgersPage() {
  const [draft, setDraft] = useState<Filters>(emptyFilters)
  const [applied, setApplied] = useState<Filters>(emptyFilters)
  const [page, setPage] = useState(1)
  const [rows, setRows] = useState<PendingLedger[]>([])
  const [total, setTotal] = useState(0)
  const [orderTotal, setOrderTotal] = useState("0")
  const [paidTotal, setPaidTotal] = useState("0")
  const [remainingTotal, setRemainingTotal] = useState("0")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    listPendingLedgers({
      q: applied.q || undefined,
      status: applied.status || undefined,
      date_from: applied.dateFrom || undefined,
      date_to: applied.dateTo || undefined,
      page: String(page),
      page_size: "20",
    })
      .then((result) => {
        if (!active) return
        setRows(result.items)
        setTotal(result.total)
        setOrderTotal(result.order_amount_total)
        setPaidTotal(result.amount_paid_total)
        setRemainingTotal(result.remaining_total)
        setError(null)
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [applied, page])

  function applyFilters() {
    setPage(1)
    setApplied({ ...draft, q: draft.q.trim() })
  }

  function clearFilters() {
    setDraft(emptyFilters)
    setApplied(emptyFilters)
    setPage(1)
  }

  const columns: DataGridColumn<PendingLedger>[] = [
    {
      key: "customer",
      header: "Customer",
      render: (row) => (
        <Link className="font-medium underline-offset-2 hover:underline" to={`/customers/${row.customer_id}`}>
          {row.customer_name}
        </Link>
      ),
    },
    {
      key: "phone",
      header: "Phone",
      render: (row) => row.customer_phone || "—",
    },
    {
      key: "order",
      header: "Order",
      render: (row) => (
        <Link className="font-medium underline-offset-2 hover:underline" to={`/orders/${row.order_id}`}>
          {row.order_number}
        </Link>
      ),
    },
    {
      key: "date",
      header: "Order date",
      render: (row) => row.order_date,
    },
    {
      key: "amount",
      header: "Amount",
      render: (row) => formatPkr(row.order_amount),
    },
    {
      key: "paid",
      header: "Paid",
      render: (row) => formatPkr(row.amount_paid),
    },
    {
      key: "remaining",
      header: "Remaining",
      render: (row) => formatPkr(row.remaining_balance),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <PaymentStatusBadge status={row.status} />,
    },
  ]

  return (
    <div>
      <PageHeader title="Pending ledgers" lede="Every order that still has a balance, across all customers." />
      <ErrorNote message={error} />
      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <StatCard label="Order amount" value={formatPkr(orderTotal)} hint="Across the filtered ledgers" />
        <StatCard label="Paid" value={formatPkr(paidTotal)} hint="Already received" />
        <StatCard label="Remaining" value={formatPkr(remainingTotal)} hint="Still to collect" />
      </div>
      <Card className="mb-4 p-4">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            applyFilters()
          }}
        >
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <SearchInput label="Customer" value={draft.q} placeholder="Name or phone" onChange={(q) => setDraft((current) => ({ ...current, q }))} />
            <Field label="Status">
              <select
                className="field"
                value={draft.status}
                onChange={(event) => setDraft((current) => ({ ...current, status: event.target.value as StatusFilter }))}
              >
                <option value="">Unpaid and partially paid</option>
                <option value="unpaid">Unpaid</option>
                <option value="partially_paid">Partially paid</option>
              </select>
            </Field>
            <Field label="From">
              <input
                className="field"
                type="date"
                value={draft.dateFrom}
                onChange={(event) => setDraft((current) => ({ ...current, dateFrom: event.target.value }))}
              />
            </Field>
            <Field label="To">
              <input
                className="field"
                type="date"
                value={draft.dateTo}
                onChange={(event) => setDraft((current) => ({ ...current, dateTo: event.target.value }))}
              />
            </Field>
          </div>
          <div className="mt-3 flex gap-2">
            <Button type="submit">Apply</Button>
            <Button type="button" variant="ghost" onClick={clearFilters}>
              Clear
            </Button>
          </div>
        </form>
      </Card>
      <DataGrid
        rows={rows}
        columns={columns}
        loading={loading}
        loadingLabel="Loading pending ledgers…"
        emptyTitle="No pending ledgers"
        emptyDetail="No unpaid or partially paid ledgers match these filters."
      />
      <Pagination page={page} pageSize={20} total={total} noun="ledgers" onPage={setPage} />
    </div>
  )
}
