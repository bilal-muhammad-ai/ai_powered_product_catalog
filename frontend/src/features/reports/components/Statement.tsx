import { Card } from "../../../components/ui"
import { formatPkr } from "../../orders/logic"

export type StatementRow = {
  label: string
  amount: string
  deduction?: boolean
  emphasis?: boolean
}

export function Statement({
  title,
  period,
  rows,
  result,
  note,
}: {
  title: string
  period: string
  rows: StatementRow[]
  result?: { label: string; value: string; tone: "positive" | "negative" }
  note: string
}) {
  return (
    <Card className="overflow-hidden">
      <div className="px-5 pt-5">
        <h2 className="text-lg font-semibold text-ink">{title}</h2>
        <p className="mt-1 text-sm text-stone-500">{period}</p>
      </div>
      <table className="mt-4 w-full text-sm">
        <thead>
          <tr className="border-b border-line text-left">
            <th className="px-5 py-3 font-semibold text-ink">Description</th>
            <th className="px-5 py-3 text-right font-semibold text-ink">Amount</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-line">
              <td className={`px-5 py-3 text-ink ${row.emphasis ? "font-semibold" : ""}`}>{row.label}</td>
              <td className={`px-5 py-3 text-right tabular-nums text-ink ${row.emphasis ? "font-semibold" : ""}`}>
                {row.deduction ? `-${formatPkr(row.amount)}` : formatPkr(row.amount)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {result ? (
        <div className="flex items-baseline justify-between gap-4 px-5 py-4">
          <p className="font-semibold text-ink">{result.label}</p>
          <p className={`text-2xl font-semibold tabular-nums ${result.tone === "negative" ? "text-red-700" : "text-green-700"}`}>
            {result.value}
          </p>
        </div>
      ) : null}
      <p className={`px-5 pb-5 text-sm text-stone-500 ${result ? "" : "pt-4"}`}>{note}</p>
    </Card>
  )
}
