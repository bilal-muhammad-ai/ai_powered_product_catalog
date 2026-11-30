import { Badge } from "../../../components/ui"
import type { LedgerStatus } from "../api"

const labels: Record<LedgerStatus, string> = {
  unpaid: "Unpaid",
  partially_paid: "Partially paid",
  paid: "Paid",
}

const tones = {
  unpaid: "warning",
  partially_paid: "copper",
  paid: "pine",
} as const

export function PaymentStatusBadge({ status }: { status: LedgerStatus }) {
  return <Badge tone={tones[status]}>{labels[status]}</Badge>
}
