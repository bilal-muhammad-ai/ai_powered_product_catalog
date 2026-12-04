import { useEffect, useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import {
  Badge,
  Button,
  ConfirmationDialog,
  DataGrid,
  DetailPanel,
  ErrorNote,
  Field,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  SlideOver,
  StatCard,
  type DataGridColumn,
} from "../../../components/ui"
import { formatPkr } from "../../orders/logic"
import {
  getDeliveryBoy,
  getDeliveryBoySummary,
  listBoyDeliveries,
  recordDeliveryPayment,
  setDeliveryBoyStatus,
  updateDeliveryBoy,
  type DeliveryBoy,
  type DeliveryBoySummary,
  type DeliveryOrder,
} from "../api"
import { DeliveryNav } from "../components/DeliveryNav"
import { DeliveryPaymentStatusBadge } from "../components/DeliveryPaymentStatusBadge"

const pageSize = 20

function moneyOpen(value: string | undefined) {
  return Number(value ?? 0) > 0
}

async function unpaidOrderIds(boyId: string) {
  const ids: string[] = []
  let page = 1
  let total = 0
  do {
    const result = await listBoyDeliveries(boyId, { page: String(page), page_size: "100" })
    total = result.total
    ids.push(...result.items.map((row) => row.order_id))
    page += 1
  } while (ids.length < total)
  return ids
}

export function DeliveryBoyDetailsPage() {
  const { boyId = "" } = useParams()
  const [boy, setBoy] = useState<DeliveryBoy | null>(null)
  const [summary, setSummary] = useState<DeliveryBoySummary | null>(null)
  const [rows, setRows] = useState<DeliveryOrder[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState("")
  const [phone, setPhone] = useState("")
  const [confirming, setConfirming] = useState(false)
  const [accountPay, setAccountPay] = useState(false)
  const [selected, setSelected] = useState<DeliveryOrder | null>(null)
  const [amount, setAmount] = useState("")
  const [saving, setSaving] = useState(false)

  async function load(nextPage = page) {
    const [person, books, orders] = await Promise.all([
      getDeliveryBoy(boyId),
      getDeliveryBoySummary(boyId),
      listBoyDeliveries(boyId, { page: String(nextPage), page_size: String(pageSize) }),
    ])
    setBoy(person)
    setSummary(books)
    setRows(orders.items)
    setTotal(orders.total)
  }

  useEffect(() => {
    let active = true
    setLoading(true)
    Promise.all([
      getDeliveryBoy(boyId),
      getDeliveryBoySummary(boyId),
      listBoyDeliveries(boyId, { page: String(page), page_size: String(pageSize) }),
    ])
      .then(([person, books, orders]) => {
        if (!active) return
        setBoy(person)
        setSummary(books)
        setRows(orders.items)
        setTotal(orders.total)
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
  }, [boyId, page])

  async function reload(message: string) {
    await load()
    setNotice(message)
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault()
    if (!boy) return
    setSaving(true)
    setError(null)
    try {
      const saved = await updateDeliveryBoy(boy.id, { name, phone })
      setBoy(saved)
      setEditing(false)
      setNotice("Delivery boy updated.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the delivery boy")
    } finally {
      setSaving(false)
    }
  }

  async function toggleStatus() {
    if (!boy) return
    setError(null)
    try {
      const saved = await setDeliveryBoyStatus(boy.id, !boy.is_active)
      setBoy(saved)
      setConfirming(false)
      setNotice(saved.is_active ? "Delivery boy activated." : "Delivery boy deactivated.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the delivery boy")
      setConfirming(false)
    }
  }

  async function submitPayment(event: FormEvent, mode: "account" | "order") {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const orderIds = mode === "account" ? await unpaidOrderIds(boyId) : selected ? [selected.order_id] : []
      if (orderIds.length === 0) {
        setError("There are no unpaid orders to settle.")
        return
      }
      await recordDeliveryPayment(orderIds, amount)
      setAccountPay(false)
      setSelected(null)
      setAmount("")
      await reload("Payment recorded.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not record the payment")
    } finally {
      setSaving(false)
    }
  }

  if (!boy && loading) return <LoadingState label="Loading delivery boy…" />
  if (!boy) {
    return (
      <div>
        <PageHeader title="Delivery boy" />
        <DeliveryNav />
        <ErrorNote message={error} />
      </div>
    )
  }

  const columns: DataGridColumn<DeliveryOrder>[] = [
    {
      key: "order",
      header: "Order number",
      render: (row) => (
        <Link className="font-medium text-ink underline-offset-2 hover:underline" to={`/orders/${row.order_id}`}>
          {row.order_number}
        </Link>
      ),
    },
    { key: "date", header: "Order date", render: (row) => row.order_date },
    { key: "fee", header: "Delivery fee", render: (row) => formatPkr(row.final_delivery_fee) },
    { key: "paid", header: "Amount paid", render: (row) => formatPkr(row.amount_paid) },
    { key: "remaining", header: "Remaining", render: (row) => formatPkr(row.outstanding_amount) },
    { key: "status", header: "Payment status", render: (row) => <DeliveryPaymentStatusBadge status={row.payment_status} /> },
    {
      key: "actions",
      header: "Action",
      render: (row) => (
        <button
          className="btn h-9 px-3"
          type="button"
          onClick={() => {
            setSelected(row)
            setAmount("")
          }}
        >
          Receive payment
        </button>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title={boy.name}
        lede={boy.phone}
        action={
          <Button type="button" disabled={!moneyOpen(summary?.remaining_total)} onClick={() => { setAccountPay(true); setAmount("") }}>
            Receive payment
          </Button>
        }
      />
      <DeliveryNav />
      <ErrorNote message={error} />
      {notice ? (
        <p role="status" className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {notice}
        </p>
      ) : null}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-4">
          <DetailPanel
            title="Delivery boy"
            action={
              <button
                className="btn-ghost h-9 px-3"
                type="button"
                onClick={() => {
                  setName(boy.name)
                  setPhone(boy.phone)
                  setEditing(true)
                }}
              >
                Edit
              </button>
            }
            items={[
              { label: "Name", value: boy.name },
              { label: "Phone", value: boy.phone },
              {
                label: "Status",
                value: <Badge tone={boy.is_active ? "pine" : "neutral"}>{boy.is_active ? "Active" : "Inactive"}</Badge>,
              },
              { label: "Remaining total", value: formatPkr(summary?.remaining_total ?? 0) },
            ]}
          />
          <button className="btn-ghost" type="button" onClick={() => setConfirming(true)}>
            {boy.is_active ? "Deactivate" : "Activate"}
          </button>
        </div>
        <div className="lg:col-span-2">
          <div className="mb-6 grid gap-3 sm:grid-cols-2">
            <StatCard label="Unpaid orders" value={summary?.unpaid_orders ?? 0} />
            <StatCard label="Remaining total" value={formatPkr(summary?.remaining_total ?? 0)} />
          </div>
          <DataGrid
            rows={rows}
            columns={columns}
            onRow={(row) => {
              setSelected(row)
              setAmount("")
            }}
            loading={loading}
            loadingLabel="Loading unpaid orders…"
            emptyTitle="No unpaid orders"
            emptyDetail="Assigned orders with a remaining delivery fee will show up here."
          />
          <Pagination page={page} pageSize={pageSize} total={total} onPage={setPage} />
        </div>
      </div>
      {editing ? (
        <Modal title="Edit delivery boy" onClose={() => setEditing(false)}>
          <form className="space-y-3" onSubmit={(event) => void saveEdit(event)}>
            <Field label="Name">
              <input className="field" required value={name} onChange={(event) => setName(event.target.value)} />
            </Field>
            <Field label="Phone">
              <input className="field" required value={phone} onChange={(event) => setPhone(event.target.value)} />
            </Field>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setEditing(false)}>
                Back
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Save changes"}
              </Button>
            </div>
          </form>
        </Modal>
      ) : null}
      {accountPay && summary ? (
        <SlideOver title="Receive payment" onClose={() => setAccountPay(false)}>
          <form className="space-y-4" onSubmit={(event) => void submitPayment(event, "account")}>
            <dl className="space-y-3 text-sm">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Delivery boy</dt>
                <dd className="mt-1">{boy.name}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Remaining total</dt>
                <dd className="mt-1 font-medium">{formatPkr(summary.remaining_total)}</dd>
              </div>
            </dl>
            <Field label="Amount to pay">
              <input className="field" inputMode="decimal" required value={amount} onChange={(event) => setAmount(event.target.value)} />
            </Field>
            <p className="text-xs text-stone-500">The payment is applied to the oldest unpaid orders first.</p>
            <div className="flex justify-end">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Record payment"}
              </Button>
            </div>
          </form>
        </SlideOver>
      ) : null}
      {selected ? (
        <SlideOver title={selected.order_number} onClose={() => setSelected(null)}>
          <dl className="space-y-3 text-sm">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Delivery boy</dt>
              <dd className="mt-1">{boy.name}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Order</dt>
              <dd className="mt-1">
                <Link className="text-copper underline-offset-2 hover:underline" to={`/orders/${selected.order_id}`}>
                  {selected.order_number}
                </Link>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Order date</dt>
              <dd className="mt-1">{selected.order_date}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Delivery fee</dt>
              <dd className="mt-1">{formatPkr(selected.final_delivery_fee)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Already paid</dt>
              <dd className="mt-1">{formatPkr(selected.amount_paid)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Remaining</dt>
              <dd className="mt-1 font-medium">{formatPkr(selected.outstanding_amount)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Payment status</dt>
              <dd className="mt-1">
                <DeliveryPaymentStatusBadge status={selected.payment_status} />
              </dd>
            </div>
          </dl>
          <form className="mt-5 space-y-4" onSubmit={(event) => void submitPayment(event, "order")}>
            <Field label="Amount to pay">
              <input className="field" inputMode="decimal" required value={amount} onChange={(event) => setAmount(event.target.value)} />
            </Field>
            <div className="flex justify-end">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Receive payment"}
              </Button>
            </div>
          </form>
        </SlideOver>
      ) : null}
      {confirming ? (
        <ConfirmationDialog
          title={boy.is_active ? "Deactivate delivery boy" : "Activate delivery boy"}
          message={
            boy.is_active
              ? `${boy.name} will stay on existing orders and cannot be assigned to new ones.`
              : `${boy.name} can be assigned to new orders again.`
          }
          confirmLabel={boy.is_active ? "Deactivate" : "Activate"}
          tone={boy.is_active ? "danger" : "primary"}
          onConfirm={() => void toggleStatus()}
          onClose={() => setConfirming(false)}
        />
      ) : null}
    </div>
  )
}
