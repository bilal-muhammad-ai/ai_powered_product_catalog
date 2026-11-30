"""customers and customer ledger

Revision ID: c1d8e4a72b05
Revises: a8f3c1d94e20
Create Date: 2026-11-30 14:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c1d8e4a72b05"
down_revision: Union[str, Sequence[str], None] = "a8f3c1d94e20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ledger_status = sa.Enum(
    "unpaid",
    "partially_paid",
    "paid",
    name="ledger_status",
    native_enum=False,
    length=20,
)


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("outstanding_balance", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("outstanding_balance >= 0", name="ck_customer_outstanding_nonnegative"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "customer_ledgers",
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("order_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("remaining_balance", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("status", ledger_status, nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("order_amount >= 0", name="ck_ledger_order_amount_nonnegative"),
        sa.CheckConstraint("amount_paid >= 0", name="ck_ledger_amount_paid_nonnegative"),
        sa.CheckConstraint("remaining_balance >= 0", name="ck_ledger_remaining_nonnegative"),
        sa.CheckConstraint("amount_paid <= order_amount", name="ck_ledger_paid_within_order"),
        sa.CheckConstraint("remaining_balance = order_amount - amount_paid", name="ck_ledger_remaining_identity"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_customer_ledgers_customer_id", "customer_ledgers", ["customer_id"])
    op.add_column("orders", sa.Column("customer_id", sa.Uuid(), nullable=True))
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_foreign_key("fk_orders_customer_id", "orders", "customers", ["customer_id"], ["id"], ondelete="RESTRICT")


def downgrade() -> None:
    op.drop_constraint("fk_orders_customer_id", "orders", type_="foreignkey")
    op.drop_index("ix_orders_customer_id", table_name="orders")
    op.drop_column("orders", "customer_id")
    op.drop_index("ix_customer_ledgers_customer_id", table_name="customer_ledgers")
    op.drop_table("customer_ledgers")
    op.drop_table("customers")
