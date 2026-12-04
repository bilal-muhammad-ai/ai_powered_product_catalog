"""delivery management

Revision ID: d4e9a1c83f70
Revises: c1d8e4a72b05
Create Date: 2026-12-03 18:50:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d4e9a1c83f70"
down_revision: Union[str, Sequence[str], None] = "c1d8e4a72b05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

delivery_status = sa.Enum(
    "ASSIGNED",
    "DELIVERED",
    "CANCELLED",
    name="delivery_status",
    native_enum=False,
    length=16,
)
delivery_payment_status = sa.Enum(
    "UNPAID",
    "PARTIALLY_PAID",
    "PAID",
    name="delivery_payment_status",
    native_enum=False,
    length=20,
)


def upgrade() -> None:
    op.add_column("orders", sa.Column("payable_total", sa.Numeric(precision=14, scale=2), nullable=True))
    op.execute("UPDATE orders SET payable_total = grand_total")
    op.alter_column("orders", "payable_total", nullable=False, server_default=sa.text("0"))
    op.create_check_constraint("ck_order_payable_nonnegative", "orders", "payable_total >= 0")

    op.create_table(
        "delivery_boys",
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "delivery_fee_settings",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("big_unit_delivery_fee", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("small_unit_delivery_fee", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("big_unit_delivery_fee >= 0", name="ck_delivery_fee_big_nonnegative"),
        sa.CheckConstraint(
            "small_unit_delivery_fee IS NULL OR small_unit_delivery_fee >= 0",
            name="ck_delivery_fee_small_nonnegative",
        ),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product_id"),
    )
    op.create_table(
        "order_deliveries",
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_boy_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_status", delivery_status, nullable=False),
        sa.Column("calculated_delivery_fee", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("final_delivery_fee", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("is_fee_overridden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("amount_paid", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("payment_status", delivery_payment_status, nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculation_breakdown", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("calculated_delivery_fee >= 0", name="ck_order_delivery_calculated_nonnegative"),
        sa.CheckConstraint("final_delivery_fee >= 0", name="ck_order_delivery_final_nonnegative"),
        sa.CheckConstraint("amount_paid >= 0", name="ck_order_delivery_paid_nonnegative"),
        sa.CheckConstraint("amount_paid <= final_delivery_fee", name="ck_order_delivery_paid_within_fee"),
        sa.ForeignKeyConstraint(["delivery_boy_id"], ["delivery_boys.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_order_deliveries_boy", "order_deliveries", ["delivery_boy_id"])
    op.create_index("ix_order_deliveries_status", "order_deliveries", ["delivery_status"])
    op.create_index("ix_order_deliveries_payment_status", "order_deliveries", ["payment_status"])


def downgrade() -> None:
    op.drop_index("ix_order_deliveries_payment_status", table_name="order_deliveries")
    op.drop_index("ix_order_deliveries_status", table_name="order_deliveries")
    op.drop_index("ix_order_deliveries_boy", table_name="order_deliveries")
    op.drop_table("order_deliveries")
    op.drop_table("delivery_fee_settings")
    op.drop_table("delivery_boys")
    op.drop_constraint("ck_order_payable_nonnegative", "orders", type_="check")
    op.drop_column("orders", "payable_total")
