import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import {
  Badge,
  Button,
  Card,
  ConfirmationDialog,
  DataGrid,
  ErrorNote,
  Field,
  PageHeader,
  Pagination,
  SearchInput,
  Modal,
  StatCard,
  type DataGridColumn,
} from "../../../components/ui"
import { formatPkr } from "../../orders/logic"
import { createCustomer, listCustomers, updateCustomer, type Customer } from "../api"
import { CustomerForm } from "../components/CustomerForm"

type StatusFilter = "all" | "active" | "archived"

export function CustomersPage() {
  const [query, setQuery] = useState("")
  const [appliedQuery, setAppliedQuery] = useState("")
  const [status, setStatus] = useState<StatusFilter>("all")
  const [appliedStatus, setAppliedStatus] = useState<StatusFilter>("all")
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState("name")
  const [direction, setDirection] = useState<"asc" | "desc">("asc")
  const [rows, setRows] = useState<Customer[]>([])
  const [total, setTotal] = useState(0)
  const [outstandingTotal, setOutstandingTotal] = useState("0")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Customer | null>(null)
  const [archiving, setArchiving] = useState<Customer | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    listCustomers({
      q: appliedQuery || undefined,
      is_active: appliedStatus === "all" ? undefined : appliedStatus === "active" ? "true" : "false",
      page: String(page),
      page_size: "20",
      sort,
      direction,
    })
      .then((result) => {
        if (!active) return
        setRows(result.items)
        setTotal(result.total)
        setOutstandingTotal(result.outstanding_total)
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
  }, [appliedQuery, appliedStatus, page, sort, direction, reloadKey])

  function applyFilters() {
    setPage(1)
    setAppliedQuery(query.trim())
    setAppliedStatus(status)
  }

  function onSort(next: string) {
    setPage(1)
    if (sort === next) {
      setDirection((current) => (current === "asc" ? "desc" : "asc"))
      return
    }
    setSort(next)
    setDirection("asc")
  }

  async function saveNew(value: { name: string; phone: string; address: string }) {
    setError(null)
    try {
      await createCustomer({ name: value.name, phone: value.phone || null, address: value.address || null })
      setCreating(false)
      setNotice("Customer created.")
      setReloadKey((value) => value + 1)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save the customer")
      throw reason
    }
  }

  async function saveEdit(value: { name: string; phone: string; address: string }) {
    if (!editing) return
    setError(null)
    try {
      await updateCustomer(editing.id, {
        name: value.name,
        phone: value.phone || null,
        address: value.address || null,
        is_active: editing.is_active,
      })
      setEditing(null)
      setNotice("Customer updated.")
      setReloadKey((value) => value + 1)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the customer")
      throw reason
    }
  }

  async function archive() {
    if (!archiving) return
    setError(null)
    try {
      await updateCustomer(archiving.id, {
        name: archiving.name,
        phone: archiving.phone,
        address: archiving.address,
        is_active: !archiving.is_active,
      })
      setNotice(archiving.is_active ? "Customer archived." : "Customer restored.")
      setArchiving(null)
      setReloadKey((value) => value + 1)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the customer")
      setArchiving(null)
    }
  }

  const columns: DataGridColumn<Customer>[] = [
    {
      key: "name",
      header: "Name",
      sortKey: "name",
      render: (row) => (
        <Link className="font-medium text-ink underline-offset-2 hover:underline" to={`/customers/${row.id}`}>
          {row.name}
        </Link>
      ),
    },
    {
      key: "phone",
      header: "Phone",
      sortKey: "phone",
      render: (row) => row.phone || "—",
    },
    {
      key: "balance",
      header: "Outstanding",
      sortKey: "outstanding_balance",
      render: (row) => formatPkr(row.outstanding_balance),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <Badge tone={row.is_active ? "pine" : "neutral"}>{row.is_active ? "Active" : "Archived"}</Badge>,
    },
    {
      key: "actions",
      header: "Actions",
      render: (row) => (
        <div className="flex flex-wrap gap-2">
          <Link className="btn-ghost h-9 px-3" to={`/customers/${row.id}`}>
            View
          </Link>
          <button className="btn-ghost h-9 px-3" type="button" onClick={() => setEditing(row)}>
            Edit
          </button>
          <button className="btn-ghost h-9 px-3" type="button" onClick={() => setArchiving(row)}>
            {row.is_active ? "Archive" : "Restore"}
          </button>
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Customers"
        lede="Keep customer records and the balance they still owe."
        action={
          <Button type="button" onClick={() => setCreating(true)}>
            New customer
          </Button>
        }
      />
      <ErrorNote message={error} />
      {notice ? (
        <p role="status" className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {notice}
        </p>
      ) : null}
      <div className="mb-6 grid gap-3 sm:grid-cols-2">
        <StatCard label="Customers" value={total} hint="Matching the current filter" />
        <StatCard label="Outstanding" value={formatPkr(outstandingTotal)} hint="Across the filtered customers" />
      </div>
      <Card className="mb-4 p-4">
        <form
          className="grid gap-3 md:grid-cols-[1fr_12rem_auto] md:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            applyFilters()
          }}
        >
          <SearchInput label="Search" value={query} placeholder="Name or phone" onChange={setQuery} />
          <Field label="Status">
            <select className="field" value={status} onChange={(event) => setStatus(event.target.value as StatusFilter)}>
              <option value="all">All</option>
              <option value="active">Active</option>
              <option value="archived">Archived</option>
            </select>
          </Field>
          <Button type="submit">Apply</Button>
        </form>
      </Card>
      <DataGrid
        rows={rows}
        columns={columns}
        sort={sort}
        direction={direction}
        onSort={onSort}
        loading={loading}
        loadingLabel="Loading customers…"
        emptyTitle="No customers"
        emptyDetail="Create a customer to start a ledger."
      />
      <Pagination page={page} pageSize={20} total={total} noun="customers" onPage={setPage} />
      {creating ? (
        <Modal title="New customer" onClose={() => setCreating(false)}>
          <CustomerForm submitLabel="Create customer" onCancel={() => setCreating(false)} onSubmit={saveNew} />
        </Modal>
      ) : null}
      {editing ? (
        <Modal title="Edit customer" onClose={() => setEditing(null)}>
          <CustomerForm
            submitLabel="Save changes"
            initial={{ name: editing.name, phone: editing.phone ?? "", address: editing.address ?? "" }}
            onCancel={() => setEditing(null)}
            onSubmit={saveEdit}
          />
        </Modal>
      ) : null}
      {archiving ? (
        <ConfirmationDialog
          title={archiving.is_active ? "Archive customer" : "Restore customer"}
          message={
            archiving.is_active
              ? `${archiving.name} will stay on file, and new orders cannot be assigned until the customer is restored.`
              : `Restore ${archiving.name} so orders can be assigned again.`
          }
          confirmLabel={archiving.is_active ? "Archive" : "Restore"}
          tone={archiving.is_active ? "danger" : "primary"}
          onClose={() => setArchiving(null)}
          onConfirm={() => void archive()}
        />
      ) : null}
    </div>
  )
}
