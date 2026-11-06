"""Create live simulation storage.

Revision ID: 0001_live_simulation
Revises:
Create Date: 2026-10-31
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_live_simulation"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "transactions",
        sa.Column("transaction_id", sa.String(length=64), primary_key=True),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("event_time", sa.DateTime(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("day_of_week", sa.String(length=16), nullable=False),
        sa.Column("is_weekend", sa.Integer(), nullable=False),
        sa.Column("hour", sa.Integer(), nullable=False),
        sa.Column("minute", sa.Integer(), nullable=False),
        sa.Column("coffee_type", sa.String(length=64), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("base_price", sa.Float(), nullable=False),
        sa.Column("unit_price", sa.Float(), nullable=False),
        sa.Column("discount_percentage", sa.Float(), nullable=False),
        sa.Column("final_unit_price", sa.Float(), nullable=False),
        sa.Column("order_revenue", sa.Float(), nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=False),
        sa.Column("customer_type", sa.String(length=32), nullable=False),
        sa.Column("weather_condition", sa.String(length=32), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("is_holiday", sa.Integer(), nullable=False),
        sa.Column("is_promotion_day", sa.Integer(), nullable=False),
        sa.Column("promotion_type", sa.String(length=64), nullable=False),
        sa.Column("ingredient_cost", sa.Float(), nullable=False),
        sa.Column("order_cost", sa.Float(), nullable=False),
        sa.Column("profit", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_transactions_date_event_time",
        "transactions",
        ["date", "event_time"],
    )
    op.create_index(
        "ix_transactions_coffee_type",
        "transactions",
        ["coffee_type"],
    )

    op.create_table(
        "daily_summaries",
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("total_customers", sa.Integer(), nullable=False),
        sa.Column("total_transactions", sa.Integer(), nullable=False),
        sa.Column("total_items_sold", sa.Integer(), nullable=False),
        sa.Column("total_revenue", sa.Float(), nullable=False),
        sa.Column("total_cost", sa.Float(), nullable=False),
        sa.Column("total_profit", sa.Float(), nullable=False),
        sa.Column("day_of_week", sa.String(length=16), nullable=False),
        sa.Column("is_weekend", sa.Integer(), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("weather_condition", sa.String(length=32), nullable=False),
        sa.Column("is_holiday", sa.Integer(), nullable=False),
        sa.Column("is_promotion_day", sa.Integer(), nullable=False),
        sa.Column("promotion_type", sa.String(length=64), nullable=False),
        sa.Column("coffee_sales", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("as_of_date", sa.Date(), nullable=False, unique=True),
        sa.Column("customers_next_day", sa.Float(), nullable=False),
        sa.Column("profit_next_7_days", sa.Float(), nullable=False),
        sa.Column(
            "most_popular_coffee_next_7_days",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_predictions_as_of_date",
        "predictions",
        ["as_of_date"],
        unique=True,
    )

    op.create_table(
        "simulation_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("current_datetime", sa.DateTime(), nullable=False),
        sa.Column("tick_seconds", sa.Float(), nullable=False),
        sa.Column("virtual_minutes_per_tick", sa.Integer(), nullable=False),
        sa.Column("opening_hour", sa.Integer(), nullable=False),
        sa.Column("closing_hour", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("simulation_state")
    op.drop_index("ix_predictions_as_of_date", table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("daily_summaries")
    op.drop_index("ix_transactions_coffee_type", table_name="transactions")
    op.drop_index("ix_transactions_date_event_time", table_name="transactions")
    op.drop_table("transactions")

