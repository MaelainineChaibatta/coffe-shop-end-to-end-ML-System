"""End-of-day orchestration backed by the relational database."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from .pipeline_service import process_closed_day
from .repository import CoffeeShopRepository


class DatabaseDayOrchestrator:
    """Close a generated day, persist its summary, and persist predictions."""

    def __init__(self, repository: CoffeeShopRepository):
        self.repository = repository

    def close_day(self, selected_date: date | str | pd.Timestamp) -> dict[str, Any]:
        normalized_date = pd.Timestamp(selected_date).normalize()
        if self.repository.daily_summary_exists(normalized_date):
            raise ValueError(f"Day {normalized_date.date()} is already closed")

        transactions = self.repository.get_transactions_for_date(normalized_date)
        if transactions.empty:
            raise ValueError(
                f"Cannot close {normalized_date.date()}: no transactions exist"
            )

        daily_history = self.repository.get_daily_history()
        if len(daily_history) < 30:
            raise ValueError(
                "At least 30 completed historical days are required before prediction"
            )

        result = process_closed_day(
            daily_history=daily_history,
            day_transactions=transactions,
        )

        self.repository.insert_daily_summary(result["daily_summary"])
        saved_prediction = self.repository.save_prediction(
            normalized_date,
            result["predictions"],
        )

        summary = result["daily_summary"].iloc[0].to_dict()
        for key, value in summary.items():
            if isinstance(value, pd.Timestamp):
                summary[key] = value.date().isoformat()
            elif hasattr(value, "item"):
                summary[key] = value.item()

        return {
            "closed_date": normalized_date.date().isoformat(),
            "daily_summary": summary,
            "predictions": {
                key: value
                for key, value in saved_prediction.items()
                if key != "as_of_date"
            },
        }

