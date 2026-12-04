import { Badge } from "../../../components/ui"
import type { DeliveryPaymentStatus } from "../api"

const labels: Record<DeliveryPaymentStatus, string> = {
  UNPAID: "Unpaid",
  PARTIALLY_PAID: "Partially paid",
  PAID: "Paid",
}

const tones = {
  UNPAID: "warning",
  PARTIALLY_PAID: "copper",
  PAID: "pine",
} as const

export function DeliveryPaymentStatusBadge({ status }: { status: DeliveryPaymentStatus }) {
  return <Badge tone={tones[status]}>{labels[status]}</Badge>
}
