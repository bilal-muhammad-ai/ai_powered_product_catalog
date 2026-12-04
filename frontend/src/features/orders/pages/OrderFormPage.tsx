import { useEffect, useState } from "react"
import { useLocation, useNavigate, useParams } from "react-router-dom"
import { ErrorNote, LoadingState, PageHeader } from "../../../components/ui"
import { confirmOrder, createOrder, readOrder, updateOrder, type OrderBody } from "../api"
import { assignDelivery, calculateStoredDeliveryFee, type DeliveryOrder, type DeliverySave } from "../../delivery/api"
import { OrderEditor, type EditorLine } from "../components/OrderEditor"

export function OrderFormPage() {
  const { orderId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [lines, setLines] = useState<EditorLine[] | null>(orderId ? null : [])
  const [date, setDate] = useState<string>()
  const [notes, setNotes] = useState("")
  const [discountType, setDiscountType] = useState<"AMOUNT" | "PERCENT">("AMOUNT")
  const [discountValue, setDiscountValue] = useState("0")
  const [delivery, setDelivery] = useState<DeliveryOrder | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const state = location.state as { error?: string } | null
    if (state?.error) setError(state.error)
  }, [location.state])

  useEffect(() => {
    if (!orderId) return
    readOrder(orderId)
      .then((order) => {
        if (order.status !== "DRAFT") {
          navigate(`/orders/${order.id}`, { replace: true })
          return
        }
        setDate(order.order_date)
        setNotes(order.notes ?? "")
        setDiscountType(order.discount_type)
        setDiscountValue(order.discount_value)
        setDelivery(order.delivery)
        setLines(
          order.items.map((item) => ({
            key: item.id,
            productId: item.product_id,
            name: item.product_name_snapshot,
            sku: item.sku_snapshot,
            sellingUnitId: item.selling_unit_id,
            sellingUnitSymbol: item.selling_unit_symbol,
            sellingPrice: item.selling_price,
            quantityUnitId: item.quantity_unit_id,
            quantityUnitSymbol: item.quantity_unit_symbol,
            quantityUnitPrice: item.quantity_unit_price,
            unitId: item.unit_id,
            quantity: item.quantity,
            unitPrice: item.unit_price,
            discountType: item.discount_type,
            discountValue: item.discount_value,
          })),
        )
      })
      .catch((reason: Error) => setError(reason.message))
  }, [orderId, navigate])

  async function save(body: OrderBody, confirm: boolean, deliverySave: DeliverySave | null) {
    const saved = orderId ? await updateOrder(orderId, body) : await createOrder(body)
    if (deliverySave?.deliveryBoyId) {
      await assignDelivery(saved.id, {
        delivery_boy_id: deliverySave.deliveryBoyId,
        apply_override: deliverySave.applyOverride,
        final_delivery_fee: deliverySave.applyOverride ? deliverySave.finalDeliveryFee : undefined,
        override_reason: deliverySave.overrideReason,
      })
      if (deliverySave.recalculate) await calculateStoredDeliveryFee(saved.id)
    }
    if (!confirm) {
      navigate(`/orders/${saved.id}`)
      return
    }
    try {
      const posted = await confirmOrder(saved.id)
      navigate(`/orders/${posted.id}`)
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Could not confirm the order"
      if (orderId) throw reason instanceof Error ? reason : new Error(message)
      navigate(`/orders/${saved.id}/edit`, { replace: true, state: { error: message } })
    }
  }

  return (
    <div>
      <PageHeader
        title={orderId ? "Edit draft order" : "Create order"}
        lede="Add products, set prices and discounts, then save a draft or confirm the order."
      />
      {lines ? (
        <OrderEditor
          initialLines={lines}
          initialDate={date}
          initialNotes={notes}
          initialDiscountType={discountType}
          initialDiscountValue={discountValue}
          initialDelivery={delivery}
          assist={!orderId}
          serverError={error}
          onSubmit={save}
          onCancel={() => navigate("/orders")}
        />
      ) : (
        <>
          <ErrorNote message={error} />
          <LoadingState label="Loading order…" />
        </>
      )}
    </div>
  )
}
