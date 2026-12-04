import { describe, expect, it } from "vitest"
import { billableDeliveryFee } from "./utils"

describe("billableDeliveryFee", () => {
  it("uses the saved delivery fee", () => {
    expect(billableDeliveryFee("150.50")).toBe(150.5)
    expect(billableDeliveryFee(80)).toBe(80)
    expect(billableDeliveryFee("")).toBe(0)
    expect(billableDeliveryFee(0)).toBe(0)
  })
})
