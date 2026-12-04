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
  PageHeader,
  Modal,
  SlideOver,
  StatCard,
  type DataGridColumn,
} from "../../../components/ui"
import { formatPkr } from "../../orders/logic"
import {
  addOrderToLedger,
  getCustomer,
  listAvailableOrders,
  listCustomerLedger,
  payAccount,
  payLedger,
  updateCustomer,
  type AvailableOrder,
  type Customer,
  type CustomerLedger,
  type CustomerLedgerList,
} from "../api"
import { CustomerForm } from "../components/CustomerForm"
import { OpeningPaymentFields, openingAmount, type OpeningStatus } from "../components/OpeningPaymentFields"
import { PaymentStatusBadge } from "../components/PaymentStatusBadge"

function moneyOpen(value: string) {
  return Number(value) > 0
}

export function CustomerDetailsPage() {
  const { customerId = "" } = useParams()
  const [customer, setCustomer] = useState<Customer | null>(null)
  const [ledger, setLedger] = useState<CustomerLedgerList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [archiving, setArchiving] = useState(false)
  const [adding, setAdding] = useState(false)
  const [accountPay, setAccountPay] = useState(false)
  const [selected, setSelected] = useState<CustomerLedger | null>(null)
  const [available, setAvailable] = useState<AvailableOrder[]>([])
  const [availableLoading, setAvailableLoading] = useState(false)
  const [chosenOrder, setChosenOrder] = useState("")
  const [openingStatus, setOpeningStatus] = useState<OpeningStatus>("unpaid")
  const [openingPaid, setOpeningPaid] = useState("")
  const [amount, setAmount] = useState("")
  const [saving, setSaving] = useState(false)

  async function load() {
    const [person, books] = await Promise.all([getCustomer(customerId), listCustomerLedger(customerId)])
    setCustomer(person)
    setLedger(books)
  }

  useEffect(() => {
    let active = true
    Promise.all([getCustomer(customerId), listCustomerLedger(customerId)])
      .then(([person, books]) => {
        if (!active) return
        setCustomer(person)
        setLedger(books)
        setError(null)
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message)
      })
    return () => {
      active = false
    }
  }, [customerId])

  async function reload(message: string) {
    await load()
    setNotice(message)
  }

  async function saveEdit(value: { name: string; phone: string; address: string }) {
    if (!customer) return
    setError(null)
    try {
      const saved = await updateCustomer(customer.id, {
        name: value.name,
        phone: value.phone || null,
        address: value.address || null,
        is_active: customer.is_active,
      })
      setCustomer(saved)
      setEditing(false)
      setNotice("Customer updated.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the customer")
      throw reason
    }
  }

  async function archive() {
    if (!customer) return
    setError(null)
    try {
      const saved = await updateCustomer(customer.id, {
        name: customer.name,
        phone: customer.phone,
        address: customer.address,
        is_active: !customer.is_active,
      })
      setCustomer(saved)
      setArchiving(false)
      setNotice(saved.is_active ? "Customer restored." : "Customer archived.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the customer")
      setArchiving(false)
    }
  }

  async function openAdd() {
    setAdding(true)
    setChosenOrder("")
    setOpeningStatus("unpaid")
    setOpeningPaid("")
    setAvailableLoading(true)
    try {
      setAvailable(await listAvailableOrders(customerId))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load orders")
      setAdding(false)
    } finally {
      setAvailableLoading(false)
    }
  }

  async function addOrder(event: FormEvent) {
    event.preventDefault()
    if (!chosenOrder) return
    const selectedOrder = available.find((order) => order.id === chosenOrder)
    const paid = selectedOrder ? openingAmount(openingStatus, openingPaid, selectedOrder.payable_total) : null
    if (!selectedOrder || paid === null) {
      setError("Enter an amount greater than zero and less than the order total.")
      return
    }
    setSaving(true)
    setError(null)
    try {
      await addOrderToLedger(customerId, chosenOrder, paid)
      setAdding(false)
      await reload("Order added to the ledger.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not add the order")
    } finally {
      setSaving(false)
    }
  }

  async function submitPayment(event: FormEvent, mode: "account" | "order") {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      if (mode === "account") {
        await payAccount(customerId, amount)
        setAccountPay(false)
      } else if (selected) {
        await payLedger(customerId, selected.id, amount)
        setSelected(null)
      }
      setAmount("")
      await reload("Payment recorded.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not record the payment")
    } finally {
      setSaving(false)
    }
  }

  if (!customer && !error) return <LoadingState label="Loading customer…" />
  if (!customer) {
    return (
      <div>
        <PageHeader title="Customer" />
        <ErrorNote message={error} />
      </div>
    )
  }

  const columns: DataGridColumn<CustomerLedger>[] = [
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
    { key: "amount", header: "Order amount", render: (row) => formatPkr(row.order_amount) },
    { key: "paid", header: "Amount paid", render: (row) => formatPkr(row.amount_paid) },
    { key: "remaining", header: "Remaining", render: (row) => formatPkr(row.remaining_balance) },
    { key: "status", header: "Payment status", render: (row) => <PaymentStatusBadge status={row.status} /> },
    {
      key: "actions",
      header: "Action",
      render: (row) =>
        row.status === "paid" ? (
          <span className="text-sm text-stone-500">Settled</span>
        ) : (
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
        title={customer.name}
        lede={customer.phone || "No phone number"}
        action={
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="ghost" onClick={() => void openAdd()}>
              Add order to ledger
            </Button>
            <Button type="button" disabled={!ledger || !moneyOpen(ledger.outstanding_balance)} onClick={() => { setAccountPay(true); setAmount("") }}>
              Receive payment
            </Button>
          </div>
        }
      />
      <ErrorNote message={error} />
      {notice ? (
        <p role="status" className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {notice}
        </p>
      ) : null}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-4">
          <DetailPanel
            title="Customer"
            action={
              <button className="btn-ghost h-9 px-3" type="button" onClick={() => setEditing(true)}>
                Edit
              </button>
            }
            items={[
              { label: "Name", value: customer.name },
              { label: "Phone", value: customer.phone || "—" },
              { label: "Address", value: customer.address || "—" },
              {
                label: "Status",
                value: <Badge tone={customer.is_active ? "pine" : "neutral"}>{customer.is_active ? "Active" : "Archived"}</Badge>,
              },
              { label: "Outstanding balance", value: formatPkr(customer.outstanding_balance) },
            ]}
          />
          <button className="btn-ghost" type="button" onClick={() => setArchiving(true)}>
            {customer.is_active ? "Archive customer" : "Restore customer"}
          </button>
        </div>
        <div className="lg:col-span-2">
          <div className="mb-6 grid gap-3 sm:grid-cols-3">
            <StatCard label="Outstanding" value={formatPkr(ledger?.outstanding_balance ?? customer.outstanding_balance)} />
            <StatCard label="Unpaid" value={ledger?.unpaid_count ?? 0} hint={`${ledger?.partially_paid_count ?? 0} partially paid`} />
            <StatCard label="Paid" value={ledger?.paid_count ?? 0} />
          </div>
          <DataGrid
            rows={ledger?.items ?? []}
            columns={columns}
            onRow={(row) => {
              setSelected(row)
              setAmount("")
            }}
            loading={!ledger && !error}
            loadingLabel="Loading ledger…"
            emptyTitle="No ledger records"
            emptyDetail="Add a confirmed order to start tracking what this customer owes."
          />
        </div>
      </div>
      {editing ? (
        <Modal title="Edit customer" onClose={() => setEditing(false)}>
          <CustomerForm
            submitLabel="Save changes"
            initial={{ name: customer.name, phone: customer.phone ?? "", address: customer.address ?? "" }}
            onCancel={() => setEditing(false)}
            onSubmit={saveEdit}
          />
        </Modal>
      ) : null}
      {adding ? (
        <SlideOver title="Add order to ledger" onClose={() => setAdding(false)}>
          <form className="space-y-4" onSubmit={(event) => void addOrder(event)}>
            <p className="text-sm text-stone-600">Confirmed orders assigned to {customer.name} that are not on a ledger yet.</p>
            {availableLoading ? <LoadingState label="Loading orders…" /> : null}
            {!availableLoading && available.length === 0 ? <p className="text-sm text-stone-600">No orders are waiting to be added.</p> : null}
            <div className="space-y-2">
              {available.map((order) => (
                <label key={order.id} className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 hover:bg-paper">
                  <input
                    type="radio"
                    name="order"
                    className="mt-1"
                    checked={chosenOrder === order.id}
                    onChange={() => {
                      setChosenOrder(order.id)
                      setOpeningStatus("unpaid")
                      setOpeningPaid("")
                    }}
                  />
                  <span>
                    <span className="block font-medium text-ink">{order.order_number}</span>
                    <span className="block text-sm text-stone-600">
                      {order.order_date} · {formatPkr(order.payable_total)}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            {chosenOrder ? (
              <OpeningPaymentFields
                status={openingStatus}
                amount={openingPaid}
                onStatus={setOpeningStatus}
                onAmount={setOpeningPaid}
              />
            ) : null}
            <div className="flex justify-end">
              <Button type="submit" disabled={!chosenOrder || saving}>
                {saving ? "Adding…" : "Add to ledger"}
              </Button>
            </div>
          </form>
        </SlideOver>
      ) : null}
      {accountPay && ledger ? (
        <SlideOver title="Receive payment" onClose={() => setAccountPay(false)}>
          <form className="space-y-4" onSubmit={(event) => void submitPayment(event, "account")}>
            <dl className="space-y-3 text-sm">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Customer</dt>
                <dd className="mt-1">{customer.name}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Outstanding balance</dt>
                <dd className="mt-1 font-medium">{formatPkr(ledger.outstanding_balance)}</dd>
              </div>
            </dl>
            <Field label="Amount to pay">
              <input className="field" inputMode="decimal" required value={amount} onChange={(event) => setAmount(event.target.value)} />
            </Field>
            <p className="text-xs text-stone-500">The payment is applied to the oldest outstanding orders first.</p>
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
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Customer</dt>
              <dd className="mt-1">{customer.name}</dd>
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
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Order amount</dt>
              <dd className="mt-1">{formatPkr(selected.order_amount)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Already paid</dt>
              <dd className="mt-1">{formatPkr(selected.amount_paid)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Remaining balance</dt>
              <dd className="mt-1 font-medium">{formatPkr(selected.remaining_balance)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Payment status</dt>
              <dd className="mt-1">
                <PaymentStatusBadge status={selected.status} />
              </dd>
            </div>
          </dl>
          {selected.status === "paid" ? null : (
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
          )}
        </SlideOver>
      ) : null}
      {archiving ? (
        <ConfirmationDialog
          title={customer.is_active ? "Archive customer" : "Restore customer"}
          message={
            customer.is_active
              ? "The ledger stays in place. New orders cannot be assigned until the customer is restored."
              : "Restore this customer so orders can be assigned again."
          }
          confirmLabel={customer.is_active ? "Archive" : "Restore"}
          tone={customer.is_active ? "danger" : "primary"}
          onClose={() => setArchiving(false)}
          onConfirm={() => void archive()}
        />
      ) : null}
    </div>
  )
}
