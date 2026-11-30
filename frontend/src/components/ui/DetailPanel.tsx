import type { ReactNode } from "react"
import { Card } from "./Card"

export function DetailPanel({
  title,
  action,
  items,
}: {
  title: string
  action?: ReactNode
  items: { label: string; value: ReactNode }[]
}) {
  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <h2 className="font-display text-xl text-ink">{title}</h2>
        {action}
      </div>
      <dl className="space-y-4">
        {items.map((item) => (
          <div key={item.label}>
            <dt className="text-xs font-semibold uppercase tracking-wide text-stone-500">{item.label}</dt>
            <dd className="mt-1 text-sm text-ink">{item.value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}
