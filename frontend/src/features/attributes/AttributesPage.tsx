import { useEffect, useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import {
  createAttribute,
  createOption,
  deleteAttribute,
  deleteOption,
  listAttributes,
  listCategories,
  updateAttribute,
} from "../../api/resources"
import type { Attribute, DataType } from "../../api/types"
import { Button, Card, ConfirmationDialog, ErrorNote, Field, Modal, PageHeader } from "../../components/ui"
import { flattenCategories } from "../../lib/tree"

const DATA_TYPES: DataType[] = ["text", "number", "boolean", "date", "single_select", "multi_select"]

type AttributeDraft = {
  id: string
  name: string
  is_required: boolean
  is_filterable: boolean
  inherit_to_children: boolean
}

function draftFrom(attribute: Attribute): AttributeDraft {
  return {
    id: attribute.id,
    name: attribute.name,
    is_required: attribute.is_required,
    is_filterable: attribute.is_filterable,
    inherit_to_children: attribute.inherit_to_children,
  }
}

function updateBody(draft: AttributeDraft) {
  return {
    name: draft.name.trim(),
    is_required: draft.is_required,
    is_filterable: draft.is_filterable,
    inherit_to_children: draft.inherit_to_children,
  }
}

export function AttributesPage() {
  const { categoryId = "" } = useParams()
  const [attributes, setAttributes] = useState<Attribute[]>([])
  const [categoryName, setCategoryName] = useState("Category")
  const [error, setError] = useState<string | null>(null)
  const [name, setName] = useState("")
  const [code, setCode] = useState("")
  const [dataType, setDataType] = useState<DataType>("text")
  const [required, setRequired] = useState(false)
  const [optionLabel, setOptionLabel] = useState<Record<string, string>>({})
  const [pendingDelete, setPendingDelete] = useState<Attribute | null>(null)
  const [editing, setEditing] = useState<AttributeDraft | null>(null)
  const [editError, setEditError] = useState<string | null>(null)

  async function reload() {
    const [rows, tree] = await Promise.all([listAttributes(categoryId), listCategories()])
    setAttributes(rows)
    const match = flattenCategories(tree).find((category) => category.id === categoryId)
    setCategoryName(match?.name ?? "Category")
  }

  useEffect(() => {
    if (!categoryId) {
      return
    }
    reload().catch((reason: Error) => setError(reason.message))
  }, [categoryId])

  async function onCreate(event: FormEvent) {
    event.preventDefault()
    setError(null)
    try {
      await createAttribute(categoryId, {
        name,
        code: code || null,
        data_type: dataType,
        is_required: required,
        is_filterable: true,
        inherit_to_children: true,
      })
      setName("")
      setCode("")
      setRequired(false)
      await reload()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save the attribute")
    }
  }

  function openEdit(attribute: Attribute) {
    setEditError(null)
    setEditing(draftFrom(attribute))
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault()
    if (!editing) return
    setEditError(null)
    try {
      await updateAttribute(editing.id, updateBody(editing))
      setEditing(null)
      await reload()
    } catch (reason) {
      setEditError(reason instanceof Error ? reason.message : "Could not update the attribute")
    }
  }

  const own = attributes.filter((attribute) => !attribute.inherited)
  const inherited = attributes.filter((attribute) => attribute.inherited)

  return (
    <div>
      <PageHeader
        title={`${categoryName} attributes`}
        lede="Fields defined here appear on the product form when this category is selected."
        action={
          <Link className="btn-ghost" to="/categories">
            Back to categories
          </Link>
        }
      />
      <ErrorNote message={error} />
      <form onSubmit={onCreate}>
        <Card className="mb-6 grid gap-3 p-4 md:grid-cols-4">
        <Field label="Name">
          <input className="field" value={name} onChange={(event) => setName(event.target.value)} required />
        </Field>
        <Field label="Code">
          <input className="field" value={code} onChange={(event) => setCode(event.target.value)} placeholder="auto" />
        </Field>
        <Field label="Type">
          <select className="field" value={dataType} onChange={(event) => setDataType(event.target.value as DataType)}>
            {DATA_TYPES.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </Field>
        <div className="flex items-end gap-3">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={required} onChange={(event) => setRequired(event.target.checked)} />
            Required
          </label>
          <button className="btn" type="submit">
            Add
          </button>
        </div>
        </Card>
      </form>
      <section className="mb-8">
        <h2 className="mb-3 font-display text-xl">On this category</h2>
        <AttributeList
          attributes={own}
          optionLabel={optionLabel}
          setOptionLabel={setOptionLabel}
          onChanged={reload}
          onError={setError}
          onDelete={setPendingDelete}
          onEdit={openEdit}
        />
      </section>
      <section>
        <h2 className="mb-3 font-display text-xl">Inherited</h2>
        {inherited.length === 0 ? <p className="text-sm text-stone-500">No inherited attributes.</p> : null}
        <div className="space-y-2">
          {inherited.map((attribute) => (
            <Card key={attribute.id} className="border-dashed px-4 py-3 text-sm">
              <p className="font-semibold">
                {attribute.name} <span className="font-mono text-xs text-stone-500">{attribute.code}</span>
              </p>
              <p className="text-stone-500">
                From {attribute.owner_category_name} · {attribute.data_type}
                {attribute.is_active ? "" : " · inactive"}
              </p>
            </Card>
          ))}
        </div>
      </section>
      {editing ? (
        <Modal
          title="Edit attribute"
          onClose={() => {
            setEditing(null)
            setEditError(null)
          }}
        >
          <form onSubmit={(event) => void saveEdit(event)}>
            <ErrorNote message={editError} />
            <div className="grid gap-3">
              <Field label="Name">
                <input
                  className="field"
                  value={editing.name}
                  onChange={(event) => setEditing({ ...editing, name: event.target.value })}
                  required
                />
              </Field>
              <div className="flex flex-wrap gap-4">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={editing.is_required}
                    onChange={(event) => setEditing({ ...editing, is_required: event.target.checked })}
                  />
                  Required
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={editing.is_filterable}
                    onChange={(event) => setEditing({ ...editing, is_filterable: event.target.checked })}
                  />
                  Filterable
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={editing.inherit_to_children}
                    onChange={(event) => setEditing({ ...editing, inherit_to_children: event.target.checked })}
                  />
                  Inherit to child categories
                </label>
              </div>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <Button
                variant="ghost"
                onClick={() => {
                  setEditing(null)
                  setEditError(null)
                }}
              >
                Back
              </Button>
              <Button type="submit">Save</Button>
            </div>
          </form>
        </Modal>
      ) : null}
      {pendingDelete ? (
        <ConfirmationDialog
          title="Delete attribute"
          message={`Delete ${pendingDelete.name}?`}
          confirmLabel="Delete"
          tone="danger"
          onClose={() => setPendingDelete(null)}
          onConfirm={() => {
            deleteAttribute(pendingDelete.id)
              .then(reload)
              .catch((reason: Error) => setError(reason.message))
              .finally(() => setPendingDelete(null))
          }}
        />
      ) : null}
    </div>
  )
}

function AttributeList({
  attributes,
  optionLabel,
  setOptionLabel,
  onChanged,
  onError,
  onDelete,
  onEdit,
}: {
  attributes: Attribute[]
  optionLabel: Record<string, string>
  setOptionLabel: (value: Record<string, string>) => void
  onChanged: () => Promise<void>
  onError: (message: string) => void
  onDelete: (attribute: Attribute) => void
  onEdit: (attribute: Attribute) => void
}) {
  if (attributes.length === 0) {
    return <p className="text-sm text-stone-500">No attributes on this category yet.</p>
  }
  return (
    <div className="space-y-3">
      {attributes.map((attribute) => (
        <Card key={attribute.id} className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-semibold">
                {attribute.name} <span className="font-mono text-xs text-stone-500">{attribute.code}</span>
              </p>
              <p className="text-sm text-stone-500">
                {attribute.data_type}
                {attribute.is_required ? " · required" : ""}
                {attribute.is_active ? "" : " · inactive"}
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="ghost" onClick={() => onEdit(attribute)}>
                Edit
              </Button>
              <Button
                variant="ghost"
                onClick={() =>
                  updateAttribute(attribute.id, { is_active: !attribute.is_active })
                    .then(onChanged)
                    .catch((reason: Error) => onError(reason.message))
                }
              >
                {attribute.is_active ? "Deactivate" : "Activate"}
              </Button>
              <Button variant="danger" onClick={() => onDelete(attribute)}>
                Delete
              </Button>
            </div>
          </div>
          {attribute.data_type === "single_select" || attribute.data_type === "multi_select" ? (
            <div className="mt-3">
              <ul className="mb-2 flex flex-wrap gap-2">
                {attribute.options.map((option) => (
                  <li key={option.id} className="flex items-center gap-2 rounded-full bg-paper px-3 py-1 text-sm">
                    {option.label}
                    <button
                      type="button"
                      className="text-stone-500"
                      onClick={() =>
                        deleteOption(option.id)
                          .then(onChanged)
                          .catch((reason: Error) => onError(reason.message))
                      }
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
              <form
                className="flex gap-2"
                onSubmit={(event) => {
                  event.preventDefault()
                  const label = optionLabel[attribute.id]?.trim()
                  if (!label) {
                    return
                  }
                  createOption(attribute.id, { label })
                    .then(async () => {
                      setOptionLabel({ ...optionLabel, [attribute.id]: "" })
                      await onChanged()
                    })
                    .catch((reason: Error) => onError(reason.message))
                }}
              >
                <input
                  className="field"
                  placeholder="New option"
                  value={optionLabel[attribute.id] ?? ""}
                  onChange={(event) => setOptionLabel({ ...optionLabel, [attribute.id]: event.target.value })}
                />
                <button className="btn-ghost" type="submit">
                  Add option
                </button>
              </form>
            </div>
          ) : null}
        </Card>
      ))}
    </div>
  )
}
