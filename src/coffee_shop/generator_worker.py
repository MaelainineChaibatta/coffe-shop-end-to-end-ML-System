"""Periodic worker that generates transactions and closes virtual days."""

from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime, time as datetime_time, timedelta
from threading import Event
from typing import Any

from .database_orchestrator import DatabaseDayOrchestrator
from .repository import CoffeeShopRepository
from .synthetic_generator import SyntheticTransactionGenerator
from .monitoring import record_worker_tick

LOGGER = logging.getLogger(__name__)


class PeriodicGeneratorWorker:
    """
    Convert real-time ticks into accelerated virtual coffee-shop time.

    Example: with five virtual minutes per tick and a two-second tick delay,
    every two real seconds generates the transactions expected during the next
    five simulated minutes.
    """

    def __init__(
        self,
        repository: CoffeeShopRepository,
        generator: SyntheticTransactionGenerator,
        orchestrator: DatabaseDayOrchestrator,
    ):
        self.repository = repository
        self.generator = generator
        self.orchestrator = orchestrator

    def initialize_state(
        self,
        *,
        tick_seconds: float | None = None,
        virtual_minutes_per_tick: int | None = None,
        opening_hour: int | None = None,
        closing_hour: int | None = None,
    ) -> dict[str, Any]:
        latest_date = self.repository.get_latest_summary_date()
        if latest_date is None:
            raise ValueError(
                "Seed daily_summaries before initializing the generator worker"
            )

        tick_seconds = tick_seconds or float(
            os.getenv("SIMULATION_TICK_SECONDS", "2")
        )
        virtual_minutes_per_tick = virtual_minutes_per_tick or int(
            os.getenv("SIMULATION_MINUTES_PER_TICK", "5")
        )
        opening_hour = opening_hour if opening_hour is not None else int(
            os.getenv("SIMULATION_OPENING_HOUR", "7")
        )
        closing_hour = closing_hour if closing_hour is not None else int(
            os.getenv("SIMULATION_CLOSING_HOUR", "19")
        )

        if tick_seconds <= 0 or virtual_minutes_per_tick <= 0:
            raise ValueError("Simulation timing values must be positive")
        if not 0 <= opening_hour <= closing_hour <= 23:
            raise ValueError("Invalid simulation business hours")

        first_generated_day = latest_date + timedelta(days=1)
        start_datetime = datetime.combine(
            first_generated_day,
            datetime_time(hour=opening_hour),
        )
        return self.repository.get_or_create_simulation_state(
            start_datetime=start_datetime,
            tick_seconds=tick_seconds,
            virtual_minutes_per_tick=virtual_minutes_per_tick,
            opening_hour=opening_hour,
            closing_hour=closing_hour,
        )

    def start(self) -> dict[str, Any]:
        if self.repository.get_simulation_state() is None:
            self.initialize_state()
        return self.repository.update_simulation_state(
            status="running",
            last_error=None,
        )

    def pause(self) -> dict[str, Any]:
        return self.repository.update_simulation_state(status="paused")

    @staticmethod
    def _closing_boundary(selected_date: date, closing_hour: int) -> datetime:
        midnight = datetime.combine(selected_date, datetime_time.min)
        return midnight + timedelta(hours=closing_hour + 1)

    def run_tick(self) -> dict[str, Any]:
        """Generate and persist exactly one accelerated simulation interval."""
        state = self.repository.get_simulation_state()
        if state is None:
            state = self.initialize_state()

        if state["status"] != "running":
            return {
                "status": state["status"],
                "current_datetime": state["current_datetime"],
                "transactions_inserted": 0,
                "day_closed": False,
            }

        current_datetime = state["current_datetime"]
        opening_hour = int(state["opening_hour"])
        closing_hour = int(state["closing_hour"])
        virtual_minutes = int(state["virtual_minutes_per_tick"])
        boundary = self._closing_boundary(current_datetime.date(), closing_hour)

        interval_end = min(
            current_datetime + timedelta(minutes=virtual_minutes),
            boundary,
        )
        interval_minutes = int(
            (interval_end - current_datetime).total_seconds() // 60
        )

        generated = self.generator.generate_for_period(
            current_datetime,
            max(1, interval_minutes),
            opening_hour=opening_hour,
            closing_hour=closing_hour,
        )
        inserted = self.repository.insert_transactions(generated)

        closed_result = None
        if interval_end >= boundary:
            closed_result = self.orchestrator.close_day(current_datetime.date())
            next_datetime = datetime.combine(
                current_datetime.date() + timedelta(days=1),
                datetime_time(hour=opening_hour),
            )
        else:
            next_datetime = interval_end

        updated_state = self.repository.update_simulation_state(
            current_datetime=next_datetime,
            status="running",
            last_error=None,
        )

        return {
            "status": updated_state["status"],
            "processed_from": current_datetime,
            "processed_to": interval_end,
            "current_datetime": updated_state["current_datetime"],
            "transactions_inserted": inserted,
            "day_closed": closed_result is not None,
            "close_result": closed_result,
        }

    def run_forever(self, stop_event: Event | None = None) -> None:
        """
        Run simulation ticks until the worker is stopped.
        Every cycle is measured using Prometheus metrics.
        """
        stopper = stop_event or Event()

        self.initialize_state()

        LOGGER.info("Synthetic transaction worker is ready")

        while not stopper.is_set():
            state = self.repository.get_simulation_state()
            delay = float(state["tick_seconds"]) if state else 2.0

            start_time = time.perf_counter()

            try:
                result = self.run_tick()
                # When the simulation is running, this is a productive
                # successful tick. Otherwise, it was intentionally skipped.
                if result["status"] == "running":
                    metric_status = "success"
                else:
                    metric_status = "skipped"

                duration_seconds = time.perf_counter()-start_time    

                record_worker_tick(
                    status=metric_status,
                    duration_seconds=duration_seconds,
                    transactions_inserted=result["transactions_inserted"],
                    day_closed=result["day_closed"]
                )

                LOGGER.info("Generator tick: %s", result)

            except Exception as error:
                # Record the failed tick before stopping the worker.
                duration_seconds = time.perf_counter()-start_time 

                record_worker_tick(
                    status="error",
                    duration_seconds=duration_seconds,
                    transactions_inserted=0,
                    day_closed=False
                )

                LOGGER.exception("Generator worker failed")

                if self.repository.get_simulation_state() is not None:
                    self.repository.update_simulation_state(
                        status="error",
                        last_error=str(error)[:500],
                    )
                raise
            
            stopper.wait(delay)

