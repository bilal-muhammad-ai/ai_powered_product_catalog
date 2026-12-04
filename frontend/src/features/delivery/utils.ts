import type { DeliveryCalculation, DeliveryOrder, DeliverySave } from "./api"

export type DeliveryDraft = {
  boyId: string
  calculatedFee: string
  finalFee: string
  reason: string
  finalTouched: boolean
  breakdown: DeliveryCalculation | null
  wantsCalculation: boolean
}

export function emptyDeliveryDraft(): DeliveryDraft {
  return {
    boyId: "",
    calculatedFee: "0",
    finalFee: "0",
    reason: "",
    finalTouched: false,
    breakdown: null,
    wantsCalculation: false,
  }
}

export function draftFromDelivery(delivery: DeliveryOrder | null | undefined): DeliveryDraft {
  if (!delivery) return emptyDeliveryDraft()
  return {
    boyId: delivery.delivery_boy_id,
    calculatedFee: delivery.calculated_delivery_fee,
    finalFee: delivery.final_delivery_fee,
    reason: delivery.override_reason ?? "",
    finalTouched: false,
    breakdown: delivery.calculation_breakdown,
    wantsCalculation: false,
  }
}

export function deliverySave(draft: DeliveryDraft): DeliverySave | null {
  if (!draft.boyId) return null
  return {
    deliveryBoyId: draft.boyId,
    applyOverride: draft.finalTouched,
    finalDeliveryFee: draft.finalFee || "0",
    overrideReason: draft.reason.trim() || null,
    recalculate: draft.wantsCalculation,
  }
}

export function billableDeliveryFee(finalFee: string | number): number {
  const value = typeof finalFee === "number" ? finalFee : Number(finalFee)
  return Number.isFinite(value) && value > 0 ? value : 0
}
