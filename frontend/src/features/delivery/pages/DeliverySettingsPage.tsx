import { useEffect, useState } from "react"
import {
  Badge,
  Button,
  Card,
  DataGrid,
  ErrorNote,
  Field,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  type DataGridColumn,
} from "../../../components/ui"
import { getProduct, listProducts, listUnits } from "../../../api/resources"
import { formatPkr } from "../../orders/logic"
import {
  createDeliverySetting,
  listDeliverySettings,
  setDeliverySettingStatus,
  updateDeliverySetting,
  type DeliveryFeeSetting,
} from "../api"
import { DeliveryNav } from "../components/DeliveryNav"

type UnitChoice = { id: string; name: string; symbol: string }

export function DeliverySettingsPage() {
  const [query, setQuery] = useState("")
  const [applied, setApplied] = useState("")
  const [page, setPage] = useState(1)
  const [rows, setRows] = useState<DeliveryFeeSetting[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<DeliveryFeeSetting | null>(null)
  const [productQuery, setProductQuery] = useState("")
  const [products, setProducts] = useState<{ id: string; name: string }[]>([])
  const [productId, setProductId] = useState("")
  const [bigUnit, setBigUnit] = useState<UnitChoice | null>(null)
  const [smallUnit, setSmallUnit] = useState<UnitChoice | null>(null)
  const [bigFee, setBigFee] = useState("")
  const [smallFee, setSmallFee] = useState("")

  useEffect(() => {
    let active = true
    setLoading(true)
    listDeliverySettings({ q: applied || undefined, page: String(page), page_size: "20" })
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

  useEffect(() => {
    if (!open || editing) return
    let active = true
    const handle = window.setTimeout(() => {
      const params = new URLSearchParams({ q: productQuery.trim(), page_size: "8", status: "active" })
      listProducts(params)
        .then((result) => {
          if (active) setProducts(result.items.map((item) => ({ id: item.id, name: item.name })))
        })
        .catch(() => {
          if (active) setProducts([])
        })
    }, 200)
    return () => {
      active = false
      window.clearTimeout(handle)
    }
  }, [productQuery, open, editing])

  async function chooseProduct(id: string) {
    setProductId(id)
    const [product, units] = await Promise.all([getProduct(id), listUnits(false)])
    const byId = new Map(units.items.map((unit) => [unit.id, unit]))
    const selling = byId.get(product.selling_unit_id)
    const quantity = product.net_quantity_unit_id ? byId.get(product.net_quantity_unit_id) : undefined
    setBigUnit(selling ? { id: selling.id, name: selling.name, symbol: selling.symbol } : null)
    setSmallUnit(quantity ? { id: quantity.id, name: quantity.name, symbol: quantity.symbol } : null)
    if (!quantity) setSmallFee("")
  }

  function openCreate() {
    setEditing(null)
    setProductId("")
    setProductQuery("")
    setBigUnit(null)
    setSmallUnit(null)
    setBigFee("")
    setSmallFee("")
    setOpen(true)
  }

  function openEdit(row: DeliveryFeeSetting) {
    setEditing(row)
    setProductId(row.product_id)
    setBigUnit({ id: row.big_unit_id, name: row.big_unit_name, symbol: row.big_unit_symbol })
    setSmallUnit(
      row.small_unit_id && row.small_unit_symbol
        ? { id: row.small_unit_id, name: row.small_unit_name || row.small_unit_symbol, symbol: row.small_unit_symbol }
        : null,
    )
    setBigFee(row.big_unit_delivery_fee)
    setSmallFee(row.small_unit_delivery_fee ?? "")
    setOpen(true)
  }

  async function save() {
    const body = {
      big_unit_delivery_fee: bigFee,
      small_unit_delivery_fee: smallUnit && smallFee.trim() ? smallFee : null,
    }
    if (editing) await updateDeliverySetting(editing.id, body)
    else await createDeliverySetting({ product_id: productId, ...body })
    setOpen(false)
    setReloadKey((value) => value + 1)
  }

  const columns: DataGridColumn<DeliveryFeeSetting>[] = [
    { key: "product", header: "Product", render: (row) => row.product_name },
    {
      key: "big",
      header: "Big unit",
      render: (row) => `${row.big_unit_name} (${row.big_unit_symbol}) · ${formatPkr(row.big_unit_delivery_fee)}`,
    },
    {
      key: "small",
      header: "Small unit",
      render: (row) =>
        row.small_unit_symbol
          ? `${row.small_unit_name} (${row.small_unit_symbol}) · ${row.small_unit_delivery_fee ? formatPkr(row.small_unit_delivery_fee) : "Not set"}`
          : "—",
    },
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
          <Button variant="ghost" onClick={() => openEdit(row)}>
            Edit
          </Button>
          <Button
            variant="ghost"
            onClick={() =>
              void setDeliverySettingStatus(row.id, !row.is_active)
                .then(() => setReloadKey((value) => value + 1))
                .catch((reason: Error) => setError(reason.message))
            }
          >
            {row.is_active ? "Deactivate" : "Activate"}
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Delivery fee settings"
        lede="One fee configuration per product, using that product's selling unit and optional quantity unit."
        action={<Button onClick={openCreate}>Add configuration</Button>}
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
            <SearchInput label="Product" value={query} onChange={setQuery} placeholder="Product name" />
          </div>
          <Button type="submit" variant="ghost">
            Search
          </Button>
        </form>
      </Card>
      <DataGrid rows={rows} columns={columns} loading={loading} emptyTitle="No delivery fees" emptyDetail="Add a fee for a product's units." />
      <Pagination page={page} pageSize={20} total={total} onPage={setPage} />
      {open ? (
        <Modal title={editing ? "Edit delivery fee" : "Add delivery fee"} onClose={() => setOpen(false)}>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault()
              void save().catch((reason: Error) => setError(reason.message))
            }}
          >
            {editing ? (
              <p className="font-medium text-ink">{editing.product_name}</p>
            ) : (
              <>
                <SearchInput label="Find product" value={productQuery} onChange={setProductQuery} placeholder="Product name" />
                <Field label="Product">
                  <select
                    className="field"
                    required
                    value={productId}
                    onChange={(event) => {
                      if (event.target.value) void chooseProduct(event.target.value)
                    }}
                  >
                    <option value="">Select a product</option>
                    {products.map((product) => (
                      <option key={product.id} value={product.id}>
                        {product.name}
                      </option>
                    ))}
                  </select>
                </Field>
              </>
            )}
            <Field label={bigUnit ? `Delivery fee per ${bigUnit.name} (${bigUnit.symbol})` : "Big unit delivery fee"}>
              <input className="field" required inputMode="decimal" min="0" value={bigFee} onChange={(event) => setBigFee(event.target.value)} />
            </Field>
            {smallUnit ? (
              <Field label={`Delivery fee per ${smallUnit.name} (${smallUnit.symbol})`}>
                <input className="field" inputMode="decimal" min="0" value={smallFee} onChange={(event) => setSmallFee(event.target.value)} />
              </Field>
            ) : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setOpen(false)}>
                Back
              </Button>
              <Button type="submit" disabled={!editing && !productId}>
                Save
              </Button>
            </div>
          </form>
        </Modal>
      ) : null}
    </div>
  )
}
