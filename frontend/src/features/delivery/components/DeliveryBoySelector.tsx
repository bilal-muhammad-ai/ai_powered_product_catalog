import { useEffect, useState } from "react"
import { Field } from "../../../components/ui"
import { listDeliveryBoys, type DeliveryBoy } from "../api"

export function DeliveryBoySelector({
  value,
  onChange,
}: {
  value: string
  onChange: (boyId: string) => void
}) {
  const [boys, setBoys] = useState<DeliveryBoy[]>([])

  useEffect(() => {
    let active = true
    listDeliveryBoys({ is_active: "true", page_size: "50", sort: "name" })
      .then((page) => {
        if (active) setBoys(page.items)
      })
      .catch(() => {
        if (active) setBoys([])
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <Field label="Delivery boy">
      <select className="field" value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">No delivery boy</option>
        {boys.map((boy) => (
          <option key={boy.id} value={boy.id}>
            {boy.name} · {boy.phone}
          </option>
        ))}
        {value && !boys.some((boy) => boy.id === value) ? <option value={value}>Current delivery boy</option> : null}
      </select>
    </Field>
  )
}
