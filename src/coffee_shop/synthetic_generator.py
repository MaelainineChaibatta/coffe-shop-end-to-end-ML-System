"""Synthetic transaction generation calibrated from historical data."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

import numpy as np
import pandas as pd

from .constants import COFFEE_COLUMNS, TRANSACTION_COLUMNS


GENERATOR_REQUIRED_COLUMNS = set(TRANSACTION_COLUMNS)


def _mode(series: pd.Series, fallback: str) -> str:
    values = series.dropna().astype(str)
    if values.empty:
        return fallback
    return str(values.mode().iloc[0])


def _probability_table(series: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    counts = series.dropna().value_counts(normalize=True)
    if counts.empty:
        raise ValueError(f"Cannot learn a distribution for {series.name}")
    return counts.index.to_numpy(), counts.to_numpy(dtype=float)


class SyntheticTransactionGenerator:
    """
    Generate new point-of-sale transactions.

    Historical data is used only to learn rates, product preferences, prices,
    quantities, weather, promotion patterns, and categorical probabilities.
    Generated dates and identifiers are always new.
    """

    def __init__(self, historical_transactions: pd.DataFrame, seed: int = 42):
        if not isinstance(historical_transactions, pd.DataFrame):
            raise TypeError("historical_transactions must be a DataFrame")

        missing = sorted(
            GENERATOR_REQUIRED_COLUMNS - set(historical_transactions.columns)
        )
        if missing:
            raise ValueError(f"Missing generator profile columns: {missing}")

        history = historical_transactions.copy()
        history["date"] = pd.to_datetime(history["date"], errors="coerce").dt.normalize()
        if history["date"].isna().any():
            raise ValueError("Historical transactions contain invalid dates")
        if history.empty:
            raise ValueError("Historical transactions cannot be empty")

        self.history = history
        self.rng = np.random.default_rng(seed)
        self._day_context_cache: dict[pd.Timestamp, dict[str, object]] = {}
        self._customer_pools: dict[pd.Timestamp, list[str]] = {}

        self._learn_event_rates()
        self._learn_product_preferences()
        self._learn_commercial_distributions()
        self._learn_daily_contexts()

    def _learn_event_rates(self) -> None:
        """Learn average transactions per minute for weekday/hour pairs."""
        distinct_days = (
            self.history[["date", "day_of_week"]]
            .drop_duplicates()
            .groupby("day_of_week")["date"]
            .nunique()
        )
        counts = self.history.groupby(["day_of_week", "hour"]).size()

        self.minute_rates: dict[tuple[str, int], float] = {}
        for (day_name, hour), count in counts.items():
            number_of_days = int(distinct_days.get(day_name, 0))
            if number_of_days:
                self.minute_rates[(str(day_name), int(hour))] = (
                    float(count) / number_of_days / 60.0
                )

        active_minutes = max(
            1,
            self.history["date"].nunique()
            * self.history["hour"].nunique()
            * 60,
        )
        self.fallback_minute_rate = len(self.history) / active_minutes

    def _learn_product_preferences(self) -> None:
        self.coffee_by_hour: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        for hour, group in self.history.groupby("hour"):
            self.coffee_by_hour[int(hour)] = _probability_table(
                group["coffee_type"]
            )
        self.default_coffee_distribution = _probability_table(
            self.history["coffee_type"]
        )

    def _learn_commercial_distributions(self) -> None:
        self.quantity_distribution = _probability_table(self.history["quantity"])
        self.payment_distribution = _probability_table(
            self.history["payment_method"].fillna(
                _mode(self.history["payment_method"], "Card")
            )
        )
        self.customer_type_distribution = _probability_table(
            self.history["customer_type"].fillna(
                _mode(self.history["customer_type"], "regular")
            )
        )

        # Recent rows better represent the current price level.
        latest_date = self.history["date"].max()
        recent = self.history.loc[
            self.history["date"] >= latest_date - pd.Timedelta(days=365)
        ]
        prices = (
            recent.groupby("coffee_type")
            .agg(
                base_price=("base_price", "median"),
                unit_price=("unit_price", "median"),
                ingredient_cost=("ingredient_cost", "median"),
            )
        )
        self.price_profiles = prices.to_dict(orient="index")

        self.discount_by_promotion: dict[str, np.ndarray] = {}
        for promotion, group in self.history.groupby("promotion_type"):
            self.discount_by_promotion[str(promotion)] = (
                group["discount_percentage"]
                .dropna()
                .to_numpy(dtype=float)
            )

    def _learn_daily_contexts(self) -> None:
        rows: list[dict[str, object]] = []
        for selected_date, group in self.history.groupby("date", sort=True):
            rows.append(
                {
                    "source_date": selected_date,
                    "month": int(selected_date.month),
                    "is_weekend": int(selected_date.dayofweek >= 5),
                    "temperature_c": float(group["temperature_c"].median()),
                    "weather_condition": _mode(
                        group["weather_condition"],
                        "Cloudy",
                    ),
                    "is_holiday": int(group["is_holiday"].mode().iloc[0]),
                    "is_promotion_day": int(
                        group["is_promotion_day"].mode().iloc[0]
                    ),
                    "promotion_type": _mode(
                        group["promotion_type"],
                        "No Promotion",
                    ),
                }
            )
        self.daily_contexts = pd.DataFrame(rows)

    def generate_day_context(self, selected_date: datetime | pd.Timestamp) -> dict:
        """Sample one coherent weather/promotion context for a generated day."""
        day = pd.Timestamp(selected_date).normalize()
        if day in self._day_context_cache:
            return self._day_context_cache[day].copy()

        candidates = self.daily_contexts.loc[
            (self.daily_contexts["month"] == day.month)
            & (self.daily_contexts["is_weekend"] == int(day.dayofweek >= 5))
        ]
        if candidates.empty:
            candidates = self.daily_contexts

        sampled_position = int(self.rng.integers(0, len(candidates)))
        sampled = candidates.iloc[sampled_position]
        context = {
            "weather_condition": str(sampled["weather_condition"]),
            "temperature_c": round(
                float(sampled["temperature_c"])
                + float(self.rng.normal(0.0, 0.5)),
                1,
            ),
            "is_holiday": int(sampled["is_holiday"]),
            "is_promotion_day": int(sampled["is_promotion_day"]),
            "promotion_type": str(sampled["promotion_type"]),
        }
        if not context["is_promotion_day"]:
            context["promotion_type"] = "No Promotion"

        self._day_context_cache[day] = context
        return context.copy()

    def _choice(self, distribution: tuple[np.ndarray, np.ndarray]):
        values, probabilities = distribution
        return self.rng.choice(values, p=probabilities)

    def _customer_id(self, day: pd.Timestamp) -> str:
        pool = self._customer_pools.setdefault(day, [])
        if pool and self.rng.random() < 0.04:
            return str(self.rng.choice(pool))
        customer_id = f"SIMC-{day:%Y%m%d}-{uuid4().hex[:10].upper()}"
        pool.append(customer_id)
        return customer_id

    def _discount(self, context: dict[str, object]) -> float:
        if not int(context["is_promotion_day"]):
            return 0.0
        choices = self.discount_by_promotion.get(str(context["promotion_type"]))
        if choices is None or len(choices) == 0:
            return 0.0
        return float(self.rng.choice(choices))

    def _generate_one(
        self,
        event_time: datetime,
        context: dict[str, object],
    ) -> dict[str, object]:
        coffee_distribution = self.coffee_by_hour.get(
            event_time.hour,
            self.default_coffee_distribution,
        )
        coffee = str(self._choice(coffee_distribution))
        if coffee not in COFFEE_COLUMNS:
            raise ValueError(f"Unsupported generated coffee: {coffee}")

        quantity = int(self._choice(self.quantity_distribution))
        price = self.price_profiles[coffee]
        base_price = round(float(price["base_price"]), 2)
        unit_price = round(float(price["unit_price"]), 2)
        ingredient_cost = round(float(price["ingredient_cost"]), 2)
        discount = round(self._discount(context), 2)
        final_unit_price = round(unit_price * (1 - discount / 100.0), 2)
        order_revenue = round(quantity * final_unit_price, 2)
        order_cost = round(quantity * ingredient_cost, 2)
        profit = round(order_revenue - order_cost, 2)

        day = pd.Timestamp(event_time).normalize()
        record = {
            "transaction_id": (
                f"SIM-{event_time:%Y%m%d%H%M}-{uuid4().hex[:10].upper()}"
            ),
            "customer_id": self._customer_id(day),
            "date": day,
            "year": event_time.year,
            "month": event_time.month,
            "day": event_time.day,
            "day_of_week": event_time.strftime("%A"),
            "is_weekend": int(event_time.weekday() >= 5),
            "hour": event_time.hour,
            "minute": event_time.minute,
            "coffee_type": coffee,
            "quantity": quantity,
            "base_price": base_price,
            "unit_price": unit_price,
            "discount_percentage": discount,
            "final_unit_price": final_unit_price,
            "order_revenue": order_revenue,
            "payment_method": str(self._choice(self.payment_distribution)),
            "customer_type": str(self._choice(self.customer_type_distribution)),
            "weather_condition": str(context["weather_condition"]),
            "temperature_c": float(context["temperature_c"]),
            "is_holiday": int(context["is_holiday"]),
            "is_promotion_day": int(context["is_promotion_day"]),
            "promotion_type": str(context["promotion_type"]),
            "ingredient_cost": ingredient_cost,
            "order_cost": order_cost,
            "profit": profit,
        }
        return {column: record[column] for column in TRANSACTION_COLUMNS}

    def generate_for_period(
        self,
        start_datetime: datetime,
        minutes: int,
        *,
        opening_hour: int = 7,
        closing_hour: int = 19,
    ) -> pd.DataFrame:
        """Generate zero or more events over a virtual-time interval."""
        if minutes < 1:
            raise ValueError("minutes must be positive")
        if not 0 <= opening_hour <= closing_hour <= 23:
            raise ValueError("invalid opening and closing hours")

        records: list[dict[str, object]] = []
        for offset in range(minutes):
            event_time = start_datetime + timedelta(minutes=offset)
            if not opening_hour <= event_time.hour <= closing_hour:
                continue

            day_name = event_time.strftime("%A")
            rate = self.minute_rates.get(
                (day_name, event_time.hour),
                self.fallback_minute_rate,
            )
            number_of_transactions = int(self.rng.poisson(rate))
            context = self.generate_day_context(event_time)
            for _ in range(number_of_transactions):
                records.append(self._generate_one(event_time, context))

        return pd.DataFrame(records, columns=TRANSACTION_COLUMNS)

