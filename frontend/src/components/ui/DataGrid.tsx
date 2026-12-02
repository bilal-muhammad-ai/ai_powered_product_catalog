import type { ReactNode } from "react"
import { DataTable, tableCellClass, tableHeadClass } from "./DataTable"
import { EmptyState } from "./EmptyState"
import { LoadingState } from "./LoadingState"

export type DataGridColumn<T> = {
  key: string
  header: string
  sortKey?: string
  render: (row: T) => ReactNode
}

export function DataGrid<T extends { id: string }>({
  rows,
  columns,
  sort,
  direction,
  onSort,
  onRow,
  emptyTitle,
  emptyDetail,
  loading = false,
  loadingLabel = "Loading…",
}: {
  rows: T[]
  columns: DataGridColumn<T>[]
  sort?: string
  direction?: "asc" | "desc"
  onSort?: (sortKey: string) => void
  onRow?: (row: T) => void
  emptyTitle: string
  emptyDetail?: string
  loading?: boolean
  loadingLabel?: string
}) {
  if (loading) {
    return (
      <div className="rounded-xl border border-line bg-white shadow-card">
        <LoadingState label={loadingLabel} />
      </div>
    )
  }

  if (rows.length === 0) {
    return (
      <div className="rounded-xl border border-line bg-white shadow-card">
        <EmptyState title={emptyTitle} detail={emptyDetail} />
      </div>
    )
  }

  const facts = columns.filter((column) => column.key !== "actions")
  const actions = columns.find((column) => column.key === "actions")

  return (
    <>
      <div className="grid gap-3 md:hidden">
        {rows.map((row) => (
          <article
            key={row.id}
            className={`rounded-xl border border-line bg-white p-4 shadow-card ${onRow ? "cursor-pointer" : ""}`}
            onClick={
              onRow
                ? (event) => {
                    const target = event.target
                    if (target instanceof Element && target.closest("a, button")) return
                    onRow(row)
                  }
                : undefined
            }
          >
            <dl className="grid grid-cols-2 gap-x-3 gap-y-3">
              {facts.map((column) => (
                <div key={column.key} className={column.key === facts[0]?.key ? "col-span-2" : ""}>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">{column.header}</dt>
                  <dd className="mt-1 text-sm text-ink">{column.render(row)}</dd>
                </div>
              ))}
            </dl>
            {actions ? <div className="mt-4 flex flex-wrap gap-2">{actions.render(row)}</div> : null}
          </article>
        ))}
      </div>
      <div className="hidden md:block">
        <DataTable>
          <thead className={tableHeadClass}>
            <tr>
              {columns.map((column) => (
                <th key={column.key} className={`${tableCellClass} sticky top-0 z-10 bg-stone-50`}>
                  {column.sortKey && onSort ? (
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 uppercase tracking-wide"
                      onClick={() => onSort(column.sortKey!)}
                    >
                      {column.header}
                      {sort === column.sortKey ? <span aria-hidden="true">{direction === "asc" ? "↑" : "↓"}</span> : null}
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.id}
                className={`border-t border-line ${onRow ? "cursor-pointer hover:bg-paper" : ""}`}
                onClick={onRow ? () => onRow(row) : undefined}
              >
                {columns.map((column) => (
                  <td key={column.key} className="px-4 py-3 align-middle" onClick={column.key === "actions" ? (event) => event.stopPropagation() : undefined}>
                    {column.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </DataTable>
      </div>
    </>
  )
}
