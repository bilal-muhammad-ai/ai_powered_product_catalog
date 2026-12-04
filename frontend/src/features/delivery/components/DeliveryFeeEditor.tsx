import { useState } from "react"
import { Button, Card, Field } from "../../../components/ui"
import { previewDeliveryFee } from "../api"
import type { DeliveryDraft } from "../utils"
import { DeliveryBoySelector } from "./DeliveryBoySelector"

export function DeliveryFeeEditor({
  lines,
  value,
  onChange,
}: {
  lines: { productId: string; quantity: string; unitId: string }[]
  value: DeliveryDraft
  onChange: (next: DeliveryDraft) => void
}) {
  const [calculating, setCalculating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function calculate() {
    if (lines.length === 0) {
      setError("Add order items before calculating the delivery fee")
      return
    }
    setCalculating(true)
    setError(null)
    try {
      const result = await previewDeliveryFee(
        lines.map((line) => ({ product_id: line.productId, quantity: line.quantity || "0", unit_id: line.unitId })),
      )
      onChange({
        ...value,
        calculatedFee: result.total_delivery_fee,
        finalFee: value.finalTouched ? value.finalFee : result.total_delivery_fee,
        breakdown: result,
        wantsCalculation: true,
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not calculate the delivery fee")
    } finally {
      setCalculating(false)
    }
  }

  return (
    <Card className="space-y-4 p-4">
      <h2 className="font-display text-xl text-ink">Delivery information</h2>
      <DeliveryBoySelector value={value.boyId} onChange={(boyId) => onChange({ ...value, boyId })} />
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="ghost" disabled={calculating} onClick={() => void calculate()}>
          {calculating ? "Calculating…" : "Calculate delivery fee"}
        </Button>
      </div>
      {error ? <p className="text-sm text-red-800">{error}</p> : null}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Delivery fee">
          <input
            className="field"
            inputMode="decimal"
            value={value.finalFee}
            onChange={(event) => onChange({ ...value, finalFee: event.target.value, finalTouched: true })}
          />
        </Field>
        <Field label="Override reason">
          <input
            className="field"
            value={value.reason}
            onChange={(event) => onChange({ ...value, reason: event.target.value, finalTouched: true })}
          />
        </Field>
      </div>
    </Card>
  )
}
