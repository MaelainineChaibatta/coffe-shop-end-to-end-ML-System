"""Relational database tables for the live coffee-shop system."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class TransactionRecord(Base):
    """One generated point-of-sale transaction."""

    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    is_weekend: Mapped[int] = mapped_column(Integer, nullable=False)
    hour: Mapped[int] = mapped_column(Integer, nullable=False)
    minute: Mapped[int] = mapped_column(Integer, nullable=False)
    coffee_type: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_price: Mapped[float] = mapped_column(Float, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    discount_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    final_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    order_revenue: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_type: Mapped[str] = mapped_column(String(32), nullable=False)
    weather_condition: Mapped[str] = mapped_column(String(32), nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    is_holiday: Mapped[int] = mapped_column(Integer, nullable=False)
    is_promotion_day: Mapped[int] = mapped_column(Integer, nullable=False)
    promotion_type: Mapped[str] = mapped_column(String(64), nullable=False)
    ingredient_cost: Mapped[float] = mapped_column(Float, nullable=False)
    order_cost: Mapped[float] = mapped_column(Float, nullable=False)
    profit: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_transactions_date_event_time", "date", "event_time"),
        Index("ix_transactions_coffee_type", "coffee_type"),
    )


class DailySummaryRecord(Base):
    """One completed business day used as model history."""

    __tablename__ = "daily_summaries"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    total_customers: Mapped[int] = mapped_column(Integer, nullable=False)
    total_transactions: Mapped[int] = mapped_column(Integer, nullable=False)
    total_items_sold: Mapped[int] = mapped_column(Integer, nullable=False)
    total_revenue: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False)
    total_profit: Mapped[float] = mapped_column(Float, nullable=False)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    is_weekend: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    weather_condition: Mapped[str] = mapped_column(String(32), nullable=False)
    is_holiday: Mapped[int] = mapped_column(Integer, nullable=False)
    is_promotion_day: Mapped[int] = mapped_column(Integer, nullable=False)
    promotion_type: Mapped[str] = mapped_column(String(64), nullable=False)
    coffee_sales: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )


class PredictionRecord(Base):
    """The three model outputs made after a business day closes."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    customers_next_day: Mapped[float] = mapped_column(Float, nullable=False)
    profit_next_7_days: Mapped[float] = mapped_column(Float, nullable=False)
    most_popular_coffee_next_7_days: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "as_of_date",
            name="predictions_as_of_date_key",
        ),
        Index(
            "ix_predictions_as_of_date",
            "as_of_date",
            unique=True,
        ),
    )


class SimulationStateRecord(Base):
    """Single-row control state read by the periodic generator worker."""

    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="paused")
    current_datetime: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    tick_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    virtual_minutes_per_tick: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
    )
    opening_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    closing_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=19)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "current_datetime": self.current_datetime,
            "tick_seconds": self.tick_seconds,
            "virtual_minutes_per_tick": self.virtual_minutes_per_tick,
            "opening_hour": self.opening_hour,
            "closing_hour": self.closing_hour,
            "last_error": self.last_error,
        }

