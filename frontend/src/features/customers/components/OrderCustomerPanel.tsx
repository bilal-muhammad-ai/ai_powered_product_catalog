import { useEffect, useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { Button, Card, LoadingState, Modal, SearchInput } from "../../../components/ui"
import { assignOrderCustomer, getOrder, type Order } from "../../orders/api"
import { formatPkr } from "../../orders/logic"
import { addOrderToLedger, createCustomer, listCustomers, type Customer } from "../api"
import { CustomerForm } from "./CustomerForm"
import { OpeningPaymentFields, openingAmount, type OpeningStatus } from "./OpeningPaymentFields"
import { PaymentStatusBadge } from "./PaymentStatusBadge"

export function OrderCustomerPanel({ order, onAssigned }: { order: Order; onAssigned: (order: Order) => void }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState("")
  const [matches, setMatches] = useState<Customer[]>([])
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [ledgerOpen, setLedgerOpen] = useState(false)
  const [openingStatus, setOpeningStatus] = useState<OpeningStatus>("unpaid")
  const [openingPaid, setOpeningPaid] = useState("")

  useEffect(() => {
    if (!open) return
    let active = true
    setSearching(true)
    const handle = window.setTimeout(() => {
      listCustomers({ q: query.trim() || undefined, is_active: "true", page_size: "8" })
        .then((page) => {
          if (active) setMatches(page.items)
        })
        .catch((reason: Error) => {
          if (active) setError(reason.message)
        })
        .finally(() => {
          if (active) setSearching(false)
        })
    }, 250)
    return () => {
      active = false
      window.clearTimeout(handle)
    }
  }, [open, query])

  async function assign(customerId: string) {
    setSaving(true)
    setError(null)
    try {
      const saved = await assignOrderCustomer(order.id, customerId)
      onAssigned(saved)
      setOpen(false)
      setNotice("Customer assigned.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not assign the customer")
    } finally {
      setSaving(false)
    }
  }

  async function createAndAssign(value: { name: string; phone: string; address: string }) {
    setError(null)
    const created = await createCustomer({ name: value.name, phone: value.phone || null, address: value.address || null })
    await assign(created.id)
  }

  async function addLedger(event: FormEvent) {
    event.preventDefault()
    if (!order.customer) return
    const paid = openingAmount(openingStatus, openingPaid, order.grand_total)
    if (paid === null) {
      setError("Enter an amount greater than zero and less than the order total.")
      return
    }
    setSaving(true)
    setError(null)
    try {
      await addOrderToLedger(order.customer.id, order.id, paid)
      onAssigned(await getOrder(order.id))
      setLedgerOpen(false)
      setNotice("Order added to the customer ledger.")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not add the order to the ledger")
    } finally {
      setSaving(false)
    }
  }

  const canAssign = order.status !== "CANCELLED" && !order.ledger
  const canAddLedger = Boolean(order.customer) && !order.ledger && (order.status === "CONFIRMED" || order.status === "COMPLETED")

  return (
    <Card className="mb-4 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-xl text-ink">Customer</h2>
          {notice ? (
            <p role="status" className="mt-2 text-sm text-emerald-800">
              {notice}
            </p>
          ) : null}
          {error ? <p className="mt-2 text-sm text-red-700">{error}</p> : null}
        </div>
        {canAssign ? (
          <Button type="button" variant={order.customer ? "ghost" : "primary"} onClick={() => setOpen(true)}>
            {order.customer ? "Change customer" : "Add customer"}
          </Button>
        ) : null}
      </div>
      {order.customer ? (
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Name</dt>
            <dd className="mt-1">
              <Link className="font-medium text-copper underline-offset-2 hover:underline" to={`/customers/${order.customer.id}`}>
                {order.customer.name}
              </Link>
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Phone</dt>
            <dd className="mt-1">{order.customer.phone || "—"}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Address</dt>
            <dd className="mt-1">{order.customer.address || "—"}</dd>
          </div>
        </dl>
      ) : (
        <p className="mt-3 text-sm text-stone-600">No customer is assigned. This order is treated as fully paid.</p>
      )}
      <div className="mt-4 border-t border-line pt-4">
        {order.ledger ? (
          <dl className="grid gap-3 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Payment status</dt>
              <dd className="mt-1">
                <PaymentStatusBadge status={order.ledger.status} />
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Amount paid</dt>
              <dd className="mt-1">{formatPkr(order.ledger.amount_paid)}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">Remaining</dt>
              <dd className="mt-1">{formatPkr(order.ledger.remaining_balance)}</dd>
            </div>
          </dl>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-stone-600">
              {order.customer
                ? "Not on a customer ledger. This order is treated as fully paid until it is added."
                : "Not on a customer ledger."}
            </p>
            {canAddLedger ? (
              <Button
                type="button"
                onClick={() => {
                  setOpeningStatus("unpaid")
                  setOpeningPaid("")
                  setLedgerOpen(true)
                }}
              >
                Add to customer ledger
              </Button>
            ) : null}
            {order.customer && order.status === "DRAFT" ? (
              <p className="w-full text-sm text-stone-500">Confirm the order before adding it to the ledger.</p>
            ) : null}
          </div>
        )}
      </div>
      {open ? (
        <Modal title={order.customer ? "Change customer" : "Add customer"} onClose={() => setOpen(false)}>
          <div className="space-y-5">
            <SearchInput label="Find a customer" value={query} placeholder="Name or phone" onChange={setQuery} />
            {searching ? <LoadingState label="Searching…" /> : null}
            <div className="space-y-2">
              {matches.map((customer) => (
                <button
                  key={customer.id}
                  type="button"
                  className="flex w-full items-center justify-between rounded-lg border border-line px-3 py-2 text-left hover:bg-paper"
                  disabled={saving}
                  onClick={() => void assign(customer.id)}
                >
                  <span>
                    <span className="block font-medium text-ink">{customer.name}</span>
                    <span className="block text-sm text-stone-500">{customer.phone || "No phone"}</span>
                  </span>
                </button>
              ))}
              {!searching && matches.length === 0 ? <p className="text-sm text-stone-500">No matching customers.</p> : null}
            </div>
            <div className="border-t border-line pt-4">
              <h3 className="mb-3 font-display text-lg text-ink">New customer</h3>
              <CustomerForm
                submitLabel="Create and assign"
                onCancel={() => setOpen(false)}
                onSubmit={async (value) => {
                  try {
                    await createAndAssign(value)
                  } catch (reason) {
                    setError(reason instanceof Error ? reason.message : "Could not create the customer")
                  }
                }}
              />
            </div>
          </div>
        </Modal>
      ) : null}
      {ledgerOpen ? (
        <Modal title="Add to customer ledger" onClose={() => setLedgerOpen(false)}>
          <form className="space-y-4" onSubmit={(event) => void addLedger(event)}>
            <p>
              {order.order_number} · {formatPkr(order.grand_total)}
            </p>
            <OpeningPaymentFields status={openingStatus} amount={openingPaid} onStatus={setOpeningStatus} onAmount={setOpeningPaid} />
            <div className="flex justify-end">
              <Button type="submit" disabled={saving}>
                {saving ? "Adding…" : "Add to ledger"}
              </Button>
            </div>
          </form>
        </Modal>
      ) : null}
    </Card>
  )
}

export function customerCancelMessage(order: Order) {
  if (order.ledger && Number(order.ledger.remaining_balance) > 0) {
    return "Cancel this order, return the stock, and clear the remaining customer balance? The ledger record is kept."
  }
  return "Cancel this order and return the stock?"
}
