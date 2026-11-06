"""Integration test for generation → database → daily ML orchestration."""

from datetime import datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from coffee_shop.constants import TRANSACTION_COLUMNS
from coffee_shop.database import Base, create_database_engine, create_session_factory
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator
from coffee_shop.generator_worker import PeriodicGeneratorWorker
from coffee_shop.repository import CoffeeShopRepository
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator


PROJECT_ROOT = Path(__file__).resolve().parents[1]


raw_df = pd.read_csv(
    PROJECT_ROOT / "data" / "raw" / "coffee_shop_transactions.csv",
    parse_dates=["date"],
)
daily_df = pd.read_csv(
    PROJECT_ROOT / "data" / "processed" / "coffee_shop_daily_clean.csv",
    parse_dates=["date"],
)

# SQLite isolates the integration test while exercising the same ORM models.
engine = create_database_engine("sqlite+pysqlite:///:memory:")
Base.metadata.create_all(engine)
repository = CoffeeShopRepository(create_session_factory(engine))

# Forty days are enough for every 30-day rolling feature.
historical_seed = daily_df.tail(40).copy()
assert repository.seed_daily_history(historical_seed) == 40

generator = SyntheticTransactionGenerator(raw_df, seed=42)
orchestrator = DatabaseDayOrchestrator(repository)
worker = PeriodicGeneratorWorker(repository, generator, orchestrator)

generated_date = historical_seed["date"].max().date() + timedelta(days=1)
opening_time = datetime.combine(generated_date, time(hour=7))

# Generate 07:00 through 19:54, then let the worker generate the last five
# minutes and automatically close the day.
generated = generator.generate_for_period(
    opening_time,
    12 * 60 + 55,
)

assert not generated.empty
assert list(generated.columns) == TRANSACTION_COLUMNS
assert generated["transaction_id"].is_unique
assert np.allclose(
    generated["order_revenue"],
    generated["quantity"] * generated["final_unit_price"],
)
assert np.allclose(
    generated["order_cost"],
    generated["quantity"] * generated["ingredient_cost"],
)
assert np.allclose(
    generated["profit"],
    generated["order_revenue"] - generated["order_cost"],
)

inserted = repository.insert_transactions(generated)
assert inserted == len(generated)
assert len(repository.get_transactions_for_date(generated_date)) == inserted

worker.initialize_state(
    tick_seconds=0.01,
    virtual_minutes_per_tick=5,
)
worker.start()
repository.update_simulation_state(
    current_datetime=datetime.combine(generated_date, time(hour=19, minute=55))
)

tick_result = worker.run_tick()

assert tick_result["day_closed"] is True
assert tick_result["close_result"]["closed_date"] == generated_date.isoformat()
assert len(repository.get_daily_history()) == 41

latest_prediction = repository.get_latest_prediction()
assert latest_prediction is not None
assert latest_prediction["as_of_date"] == generated_date

state = repository.get_simulation_state()
assert state is not None
assert state["status"] == "running"
assert state["current_datetime"] == datetime.combine(
    generated_date + timedelta(days=1),
    time(hour=7),
)

print("Live database backend integration test passed.")

