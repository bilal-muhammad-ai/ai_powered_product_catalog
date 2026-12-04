import enum


class DeliveryPaymentStatus(str, enum.Enum):
    unpaid = "UNPAID"
    partially_paid = "PARTIALLY_PAID"
    paid = "PAID"
