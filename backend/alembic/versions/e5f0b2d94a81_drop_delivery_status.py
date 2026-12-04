"""drop delivery status

Revision ID: e5f0b2d94a81
Revises: d4e9a1c83f70
Create Date: 2026-12-04 10:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5f0b2d94a81"
down_revision: Union[str, Sequence[str], None] = "d4e9a1c83f70"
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


def upgrade() -> None:
    op.drop_index("ix_order_deliveries_status", table_name="order_deliveries")
    op.drop_column("order_deliveries", "delivery_status")
    op.drop_column("order_deliveries", "delivered_at")


def downgrade() -> None:
    op.add_column("order_deliveries", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "order_deliveries",
        sa.Column("delivery_status", delivery_status, nullable=False, server_default="ASSIGNED"),
    )
    op.alter_column("order_deliveries", "delivery_status", server_default=None)
    op.create_index("ix_order_deliveries_status", "order_deliveries", ["delivery_status"])
