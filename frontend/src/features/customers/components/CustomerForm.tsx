import { useState, type FormEvent } from "react"
import { Button, Field } from "../../../components/ui"

export function CustomerForm({
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial?: { name: string; phone: string; address: string }
  submitLabel: string
  onSubmit: (value: { name: string; phone: string; address: string }) => Promise<void>
  onCancel: () => void
}) {
  const [name, setName] = useState(initial?.name ?? "")
  const [phone, setPhone] = useState(initial?.phone ?? "")
  const [address, setAddress] = useState(initial?.address ?? "")
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    try {
      await onSubmit({ name: name.trim(), phone: phone.trim(), address: address.trim() })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="space-y-4" onSubmit={(event) => void submit(event)}>
      <Field label="Name">
        <input className="field" value={name} required autoFocus onChange={(event) => setName(event.target.value)} />
      </Field>
      <Field label="Phone">
        <input className="field" value={phone} inputMode="tel" onChange={(event) => setPhone(event.target.value)} />
      </Field>
      <Field label="Address">
        <textarea className="field" value={address} onChange={(event) => setAddress(event.target.value)} />
      </Field>
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" onClick={onCancel} disabled={saving}>
          Back
        </Button>
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : submitLabel}
        </Button>
      </div>
    </form>
  )
}
