import { Field } from "../../../components/ui"

export type OpeningStatus = "unpaid" | "partially_paid" | "paid"

export function openingAmount(status: OpeningStatus, entered: string, orderTotal: string): string | null {
  if (status === "unpaid") return "0"
  if (status === "paid") return orderTotal
  const amount = entered.trim()
  const value = Number(amount)
  const total = Number(orderTotal)
  if (!amount || !Number.isFinite(value) || value <= 0 || value >= total) return null
  return amount
}

export function OpeningPaymentFields({
  status,
  amount,
  onStatus,
  onAmount,
}: {
  status: OpeningStatus
  amount: string
  onStatus: (status: OpeningStatus) => void
  onAmount: (amount: string) => void
}) {
  return (
    <div className="space-y-3">
      <Field label="Payment status">
        <select className="field" value={status} onChange={(event) => onStatus(event.target.value as OpeningStatus)}>
          <option value="unpaid">Unpaid</option>
          <option value="partially_paid">Partially paid</option>
          <option value="paid">Paid</option>
        </select>
      </Field>
      {status === "partially_paid" ? (
        <Field label="Amount paid">
          <input className="field" inputMode="decimal" required value={amount} onChange={(event) => onAmount(event.target.value)} />
        </Field>
      ) : null}
    </div>
  )
}
