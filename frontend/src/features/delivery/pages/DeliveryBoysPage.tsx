import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import {
  Badge,
  Button,
  Card,
  ConfirmationDialog,
  DataGrid,
  ErrorNote,
  Field,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  type DataGridColumn,
} from "../../../components/ui"
import { formatPkr } from "../../orders/logic"
import {
  createDeliveryBoy,
  listDeliveryBoys,
  setDeliveryBoyStatus,
  updateDeliveryBoy,
  type DeliveryBoyRow,
} from "../api"
import { DeliveryNav } from "../components/DeliveryNav"

export function DeliveryBoysPage() {
  const navigate = useNavigate()
  const [query, setQuery] = useState("")
  const [applied, setApplied] = useState("")
  const [page, setPage] = useState(1)
  const [rows, setRows] = useState<DeliveryBoyRow[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [editing, setEditing] = useState<DeliveryBoyRow | null>(null)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState("")
  const [phone, setPhone] = useState("")
  const [confirming, setConfirming] = useState<DeliveryBoyRow | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    listDeliveryBoys({ q: applied || undefined, page: String(page), page_size: "20" })
      .then((result) => {
        if (!active) return
        setRows(result.items)
        setTotal(result.total)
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
  }, [applied, page, reloadKey])

  function openCreate() {
    setEditing(null)
    setName("")
    setPhone("")
    setCreating(true)
  }

  function openEdit(row: DeliveryBoyRow) {
    setEditing(row)
    setName(row.name)
    setPhone(row.phone)
    setCreating(true)
  }

  async function save() {
    setError(null)
    if (editing) await updateDeliveryBoy(editing.id, { name, phone })
    else await createDeliveryBoy({ name, phone })
    setCreating(false)
    setReloadKey((value) => value + 1)
  }

  async function toggleStatus() {
    if (!confirming) return
    await setDeliveryBoyStatus(confirming.id, !confirming.is_active)
    setConfirming(null)
    setReloadKey((value) => value + 1)
  }

  const columns: DataGridColumn<DeliveryBoyRow>[] = [
    { key: "name", header: "Delivery boy", render: (row) => row.name },
    { key: "phone", header: "Phone", render: (row) => row.phone },
    { key: "unpaid", header: "Unpaid orders", render: (row) => row.unpaid_orders },
    { key: "remaining", header: "Remaining total", render: (row) => formatPkr(row.remaining_total) },
    {
      key: "status",
      header: "Status",
      render: (row) => <Badge tone={row.is_active ? "pine" : "neutral"}>{row.is_active ? "Active" : "Inactive"}</Badge>,
    },
    {
      key: "actions",
      header: "",
      render: (row) => (
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" onClick={() => navigate(`/delivery/${row.id}`)}>
            View
          </Button>
          <Button variant="ghost" onClick={() => openEdit(row)}>
            Edit
          </Button>
          <Button variant="ghost" onClick={() => setConfirming(row)}>
            {row.is_active ? "Deactivate" : "Activate"}
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Delivery boys"
        lede="People who can be assigned to an order. Inactive boys stay on past deliveries."
        action={
          <Button onClick={openCreate}>Add delivery boy</Button>
        }
      />
      <DeliveryNav />
      <ErrorNote message={error} />
      <Card className="mb-4 p-4">
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault()
            setPage(1)
            setApplied(query.trim())
          }}
        >
          <div className="min-w-0 flex-1">
            <SearchInput label="Search" value={query} onChange={setQuery} placeholder="Name or phone" />
          </div>
          <Button type="submit" variant="ghost">
            Search
          </Button>
        </form>
      </Card>
      <DataGrid
        rows={rows}
        columns={columns}
        loading={loading}
        emptyTitle="No delivery boys"
        emptyDetail="Add the first delivery boy to start assigning orders."
        onRow={(row) => navigate(`/delivery/${row.id}`)}
      />
      <Pagination page={page} pageSize={20} total={total} onPage={setPage} />
      {creating ? (
        <Modal title={editing ? "Edit delivery boy" : "Add delivery boy"} onClose={() => setCreating(false)}>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault()
              void save().catch((reason: Error) => setError(reason.message))
            }}
          >
            <Field label="Name">
              <input className="field" required value={name} onChange={(event) => setName(event.target.value)} />
            </Field>
            <Field label="Phone">
              <input className="field" required value={phone} onChange={(event) => setPhone(event.target.value)} />
            </Field>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setCreating(false)}>
                Back
              </Button>
              <Button type="submit">Save</Button>
            </div>
          </form>
        </Modal>
      ) : null}
      {confirming ? (
        <ConfirmationDialog
          title={confirming.is_active ? "Deactivate delivery boy" : "Activate delivery boy"}
          message={
            confirming.is_active
              ? `${confirming.name} will stay on existing orders and cannot be assigned to new ones.`
              : `${confirming.name} can be assigned to new orders again.`
          }
          confirmLabel={confirming.is_active ? "Deactivate" : "Activate"}
          tone={confirming.is_active ? "danger" : "primary"}
          onConfirm={() => void toggleStatus().catch((reason: Error) => setError(reason.message))}
          onClose={() => setConfirming(null)}
        />
      ) : null}
    </div>
  )
}
