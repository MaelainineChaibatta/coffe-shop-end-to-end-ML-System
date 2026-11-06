"""Database repository: the only layer that knows ORM query details."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable, Mapping

import pandas as pd
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from .constants import COFFEE_COLUMNS, TRANSACTION_COLUMNS
from .database import session_scope
from .db_models import (
    DailySummaryRecord,
    PredictionRecord,
    SimulationStateRecord,
    TransactionRecord,
)


DAILY_BASE_COLUMNS = [
    "date",
    "total_customers",
    "total_transactions",
    "total_items_sold",
    "total_revenue",
    "total_cost",
    "total_profit",
    "day_of_week",
    "is_weekend",
    "temperature_c",
    "weather_condition",
    "is_holiday",
    "is_promotion_day",
    "promotion_type",
]


def _python_value(value: Any) -> Any:
    """Convert pandas/NumPy scalars to values accepted by SQL drivers."""
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if hasattr(value, "item"):
        return value.item()
    return value


def _normal_date(value: Any) -> date:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        raise ValueError(f"Invalid date value: {value!r}")
    return parsed.date()


class CoffeeShopRepository:
    """Persistence operations used by the worker, API, and orchestrator."""

    def __init__(self, session_factory: sessionmaker[Session]):
        self.session_factory = session_factory

    def ping(self) -> bool:
        """Run the smallest possible query to verify database connectivity."""
        with session_scope(self.session_factory) as session:
            session.execute(text("SELECT 1"))
        return True

    def insert_transactions(
        self,
        transactions: pd.DataFrame | Iterable[Mapping[str, Any]],
    ) -> int:
        """Insert generated transaction rows and return the inserted count."""
        if isinstance(transactions, pd.DataFrame):
            records = transactions.to_dict(orient="records")
        else:
            records = list(transactions)

        if not records:
            return 0

        missing = sorted(
            set(TRANSACTION_COLUMNS) - set(records[0])
        )
        if missing:
            raise ValueError(f"Missing transaction fields: {missing}")

        orm_rows: list[TransactionRecord] = []
        for record in records:
            transaction_date = _normal_date(record["date"])
            event_time = datetime.combine(
                transaction_date,
                datetime.min.time(),
            ).replace(
                hour=int(record["hour"]),
                minute=int(record["minute"]),
            )

            values = {
                column: _python_value(record[column])
                for column in TRANSACTION_COLUMNS
            }
            values["date"] = transaction_date
            values["event_time"] = event_time
            orm_rows.append(TransactionRecord(**values))

        with session_scope(self.session_factory) as session:
            session.add_all(orm_rows)

        return len(orm_rows)

    def get_transactions_for_date(self, value: Any) -> pd.DataFrame:
        """Return one day in the original 27-column transaction contract."""
        selected_date = _normal_date(value)
        with session_scope(self.session_factory) as session:
            rows = session.scalars(
                select(TransactionRecord)
                .where(TransactionRecord.date == selected_date)
                .order_by(TransactionRecord.event_time, TransactionRecord.transaction_id)
            ).all()

        records = [
            {
                column: getattr(row, column)
                for column in TRANSACTION_COLUMNS
            }
            for row in rows
        ]
        return pd.DataFrame(records, columns=TRANSACTION_COLUMNS)

    def get_recent_transactions(self, limit: int = 50) -> pd.DataFrame:
        if limit < 1:
            raise ValueError("limit must be positive")
        with session_scope(self.session_factory) as session:
            rows = session.scalars(
                select(TransactionRecord)
                .order_by(TransactionRecord.event_time.desc())
                .limit(limit)
            ).all()
        return pd.DataFrame(
            [
                {column: getattr(row, column) for column in TRANSACTION_COLUMNS}
                for row in rows
            ],
            columns=TRANSACTION_COLUMNS,
        )

    def get_live_metrics(self) -> dict[str, Any]:
        """Calculate current-day dashboard metrics from persisted events."""
        state = self.get_simulation_state()
        if state is not None:
            selected_date = state["current_datetime"].date()
            virtual_datetime = state["current_datetime"]
            status = str(state["status"])
        else:
            with session_scope(self.session_factory) as session:
                selected_date = session.scalar(
                    select(func.max(TransactionRecord.date))
                )
            virtual_datetime = None
            status = "not_initialized"

        if selected_date is None:
            transactions = pd.DataFrame(columns=TRANSACTION_COLUMNS)
        else:
            transactions = self.get_transactions_for_date(selected_date)

        if transactions.empty:
            coffee_sales: dict[str, int] = {}
            top_coffee = None
        else:
            coffee_totals = (
                transactions.groupby("coffee_type")["quantity"]
                .sum()
                .sort_values(ascending=False)
            )
            coffee_sales = {
                str(coffee): int(quantity)
                for coffee, quantity in coffee_totals.items()
            }
            top_coffee = str(coffee_totals.index[0])

        return {
            "date": selected_date,
            "virtual_datetime": virtual_datetime,
            "simulation_status": status,
            "total_customers": int(transactions["customer_id"].nunique()),
            "total_transactions": int(
                transactions["transaction_id"].nunique()
            ),
            "total_items_sold": int(transactions["quantity"].sum()),
            "total_revenue": float(transactions["order_revenue"].sum()),
            "total_cost": float(transactions["order_cost"].sum()),
            "total_profit": float(transactions["profit"].sum()),
            "top_coffee": top_coffee,
            "coffee_sales": coffee_sales,
        }

    def seed_daily_history(
        self,
        daily_history: pd.DataFrame,
        *,
        skip_existing: bool = True,
    ) -> int:
        """Load historical daily rows needed by rolling model features."""
        required = set(DAILY_BASE_COLUMNS + COFFEE_COLUMNS)
        missing = sorted(required - set(daily_history.columns))
        if missing:
            raise ValueError(f"Missing daily-history fields: {missing}")

        inserted = 0
        with session_scope(self.session_factory) as session:
            for _, row in daily_history.iterrows():
                selected_date = _normal_date(row["date"])
                existing = session.get(DailySummaryRecord, selected_date)
                if existing:
                    if skip_existing:
                        continue
                    raise ValueError(f"Daily summary {selected_date} already exists")

                values = {
                    column: _python_value(row[column])
                    for column in DAILY_BASE_COLUMNS
                    if column != "date"
                }
                values["date"] = selected_date
                values["coffee_sales"] = {
                    coffee: int(row[coffee])
                    for coffee in COFFEE_COLUMNS
                }
                session.add(DailySummaryRecord(**values))
                inserted += 1

        return inserted

    def insert_daily_summary(self, daily_summary: pd.DataFrame) -> None:
        """Persist the one-row output of aggregate_day()."""
        if not isinstance(daily_summary, pd.DataFrame) or len(daily_summary) != 1:
            raise ValueError("daily_summary must be a one-row DataFrame")
        self.seed_daily_history(daily_summary, skip_existing=False)

    def daily_summary_exists(self, value: Any) -> bool:
        selected_date = _normal_date(value)
        with session_scope(self.session_factory) as session:
            return session.get(DailySummaryRecord, selected_date) is not None

    def get_latest_summary_date(self) -> date | None:
        with session_scope(self.session_factory) as session:
            return session.scalar(select(func.max(DailySummaryRecord.date)))

    def get_daily_history(self, limit: int | None = None) -> pd.DataFrame:
        """Rebuild the 29-column DataFrame expected by feature_service."""
        with session_scope(self.session_factory) as session:
            rows = session.scalars(
                select(DailySummaryRecord).order_by(DailySummaryRecord.date)
            ).all()

        if limit is not None:
            if limit < 1:
                raise ValueError("limit must be positive")
            rows = rows[-limit:]

        records: list[dict[str, Any]] = []
        for row in rows:
            record = {
                column: getattr(row, column)
                for column in DAILY_BASE_COLUMNS
            }
            record.update(
                {
                    coffee: int((row.coffee_sales or {}).get(coffee, 0))
                    for coffee in COFFEE_COLUMNS
                }
            )
            records.append(record)

        return pd.DataFrame(
            records,
            columns=DAILY_BASE_COLUMNS + COFFEE_COLUMNS,
        )

    def save_prediction(
        self,
        as_of_date: Any,
        predictions: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Insert or update one prediction snapshot (idempotent by date)."""
        selected_date = _normal_date(as_of_date)
        values = {
            "customers_next_day": float(predictions["customers_next_day"]),
            "profit_next_7_days": float(predictions["profit_next_7_days"]),
            "most_popular_coffee_next_7_days": str(
                predictions["most_popular_coffee_next_7_days"]
            ),
        }

        with session_scope(self.session_factory) as session:
            row = session.scalar(
                select(PredictionRecord).where(
                    PredictionRecord.as_of_date == selected_date
                )
            )
            if row is None:
                row = PredictionRecord(as_of_date=selected_date, **values)
                session.add(row)
            else:
                for key, value in values.items():
                    setattr(row, key, value)

        return {"as_of_date": selected_date, **values}

    def get_latest_prediction(self) -> dict[str, Any] | None:
        with session_scope(self.session_factory) as session:
            row = session.scalar(
                select(PredictionRecord)
                .order_by(PredictionRecord.as_of_date.desc())
                .limit(1)
            )
        if row is None:
            return None
        return {
            "as_of_date": row.as_of_date,
            "customers_next_day": row.customers_next_day,
            "profit_next_7_days": row.profit_next_7_days,
            "most_popular_coffee_next_7_days": (
                row.most_popular_coffee_next_7_days
            ),
        }

    def get_or_create_simulation_state(
        self,
        *,
        start_datetime: datetime,
        tick_seconds: float,
        virtual_minutes_per_tick: int,
        opening_hour: int,
        closing_hour: int,
    ) -> dict[str, Any]:
        with session_scope(self.session_factory) as session:
            row = session.get(SimulationStateRecord, 1)
            if row is None:
                row = SimulationStateRecord(
                    id=1,
                    status="paused",
                    current_datetime=start_datetime,
                    tick_seconds=tick_seconds,
                    virtual_minutes_per_tick=virtual_minutes_per_tick,
                    opening_hour=opening_hour,
                    closing_hour=closing_hour,
                )
                session.add(row)
                session.flush()
            return row.as_dict()

    def get_simulation_state(self) -> dict[str, Any] | None:
        with session_scope(self.session_factory) as session:
            row = session.get(SimulationStateRecord, 1)
            return None if row is None else row.as_dict()

    def update_simulation_state(self, **changes: Any) -> dict[str, Any]:
        allowed = {
            "status",
            "current_datetime",
            "tick_seconds",
            "virtual_minutes_per_tick",
            "opening_hour",
            "closing_hour",
            "last_error",
        }
        unknown = sorted(set(changes) - allowed)
        if unknown:
            raise ValueError(f"Unknown simulation-state fields: {unknown}")

        with session_scope(self.session_factory) as session:
            row = session.get(SimulationStateRecord, 1)
            if row is None:
                raise ValueError("Simulation state has not been initialized")
            for key, value in changes.items():
                setattr(row, key, value)
            session.flush()
            return row.as_dict()

