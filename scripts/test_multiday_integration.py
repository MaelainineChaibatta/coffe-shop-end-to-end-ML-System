"""
Prepare an isolated environment for the multi-day integration test.

This first part does not run the simulation yet. It creates a temporary
database, inserts historical data and prepares all required services.

"""
import numpy as np 
from pathlib import Path
import pandas as pd
from coffee_shop.database import (
    Base,
    create_database_engine,
    create_session_factory,
)
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator
from coffee_shop.generator_worker import PeriodicGeneratorWorker
from coffee_shop.repository import CoffeeShopRepository
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator
from datetime import datetime ,time ,timedelta

# __file__ is the current test script.
# parents[1] moves from scripts/ to the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

raw_df = pd.read_csv(
    PROJECT_ROOT
    / "data"
    / "raw"
    / "coffee_shop_transactions.csv",
    parse_dates=["date"],
)

# Daily aggregated historical data.
# Each row represents one completed day.
daily_df = pd.read_csv(
    PROJECT_ROOT
    / "data"
    / "processed"
    / "coffee_shop_daily_clean.csv",
    parse_dates=["date"],
)

# ------------------------------------------------------------------
# 2. Create an isolated test database
# ------------------------------------------------------------------
# ":memory:" means SQLite creates the database inside memory.
# It disappears automatically after this script finishes.
engine = create_database_engine(
    "sqlite+pysqlite:///:memory:"
)

# Read the SQLAlchemy table classes and create their tables
# inside the temporary database.
Base.metadata.create_all(engine)

# ------------------------------------------------------------------
# 3. Create the repository
# ------------------------------------------------------------------
# The session factory creates database sessions when the repository
# needs to read or write data.
session_factory = create_session_factory(engine)

# The repository provides clear methods for database operations.
repository = CoffeeShopRepository(session_factory)

# ------------------------------------------------------------------
# 4. Insert enough historical data for feature engineering
# ------------------------------------------------------------------
# Sort by date to make sure the data is chronological.
daily_df = (
    daily_df
    .sort_values("date")
    .reset_index(drop=True)
)

# The models contain 30-day rolling features.
# We use 40 days so every required feature can be calculated.
historical_seed = daily_df.tail(40).copy()

# Insert these historical days into the temporary database.
inserted_days = repository.seed_daily_history(historical_seed)

# ------------------------------------------------------------------
# 5. Prepare the simulation components
# ------------------------------------------------------------------
# The generator creates realistic synthetic transactions.
# A fixed seed makes the generated data repeatable between test runs.

generator = SyntheticTransactionGenerator(
    raw_df,
    seed=42
)

# The orchestrator handles the end-of-day process:
# aggregation -> feature engineering -> prediction -> database storage.
orchestrator = DatabaseDayOrchestrator(repository)

# The worker advances virtual time and asks the generator to create
# transactions. It also calls the orchestrator when a day closes.
worker = PeriodicGeneratorWorker(
    repository,
    generator,
    orchestrator
)

# ------------------------------------------------------------------
# 6. Validate the initial integration-test state
# ------------------------------------------------------------------
# All 40 selected historical days should have been inserted.
assert inserted_days == 40

# Reading the history from the database should also return 40 days.
stored_history = repository.get_daily_history()
assert len(stored_history) == 40

# No synthetic transaction has been generated yet.
recent_transactions = repository.get_recent_transactions()

assert recent_transactions.empty

latest_prediction = repository.get_latest_prediction()
assert latest_prediction is None

# The worker has not been initialized yet, so no simulation state
# should exist in the database.
simulation_state = repository.get_simulation_state()
assert simulation_state is None

print("multi-day integration env prepared...")

# ------------------------------------------------------------------
# 7. Determine when the simulation should begin
# ------------------------------------------------------------------
# Find the final date stored in our 40-day historical dataset.
#
# pandas returns a Timestamp, so .date() converts it into a standard
# Python date object.
latest_historical_date = (
    historical_seed["date"]
    .max()
    .date()
)

# The first generated day must come immediately after the final
# historical day.
expected_first_date = (
    latest_historical_date
    + timedelta(days=1)
)

# The coffee shop should begin its simulated day at 07:00.
#
# datetime.combine() combines:
# - the expected starting date
# - the opening time
expected_start_datetime = datetime.combine(
    expected_first_date,
    time(hour=7)
)

# ------------------------------------------------------------------
# 8. Initialize the simulation state
# ------------------------------------------------------------------
# Initialize the worker with Turbo simulation settings:
#
# Every 0.5 real seconds, the worker will advance the virtual
# coffee shop by 15 minutes.
#
# We only initialize the state here. We are not generating
# transactions yet.
initialized_state = worker.initialize_state(
    tick_seconds=0.5,
    virtual_minutes_per_tick=15,
    opening_hour=7,
    closing_hour=19
)

# ------------------------------------------------------------------
# 9. Validate the initialized state
# ------------------------------------------------------------------
# A newly initialized worker starts paused.
assert initialized_state["status"] == "paused"

# The virtual clock should point to 07:00 on the first generated day.
assert (
    initialized_state["current_datetime"] 
    == expected_start_datetime
)

# Confirm that the Turbo timing configuration was stored correctly.
assert initialized_state["tick_seconds"] == 0.5
assert initialized_state["virtual_minutes_per_tick"] == 15

# Confirm the simulated coffee-shop business hours.
assert initialized_state["opening_hour"] == 7
assert initialized_state["closing_hour"] == 19 

# The worker should not contain an error when it is initialized.
assert initialized_state["last_error"] is None 

# ------------------------------------------------------------------
# 10. Start the worker
# ------------------------------------------------------------------

# start() changes the simulation status from paused to running.
#
# It does not generate a transaction by itself. Transactions are
# generated later when run_tick() is called.
started_state = worker.start() 

# ------------------------------------------------------------------
# 11. Validate the running state
# ------------------------------------------------------------------
# The worker should now be ready to process simulation ticks.
assert started_state["status"] == "running"
assert (
    started_state["current_datetime"]
    == expected_start_datetime
)

# The Turbo configuration should remain unchanged after starting.
assert started_state["tick_seconds"] == 0.5
assert started_state["virtual_minutes_per_tick"] == 15

# No tick has run yet, so no transaction should exist.
recent_transactions = repository.get_recent_transactions()
assert recent_transactions.empty 

# No simulated day has closed yet, so no prediction should exist.
latest_prediction = repository.get_latest_prediction()
assert latest_prediction is None 

print("worker initialized and started corrctly...")

# ------------------------------------------------------------------
# 12. Run the first simulation tick
# ------------------------------------------------------------------
first_tick_result = worker.run_tick()

expected_tick_end = (
    expected_start_datetime
    +timedelta(minutes=15)
)

assert first_tick_result["status"] == "running"
assert (
    first_tick_result["processed_from"]
    == expected_start_datetime
)
assert (
    first_tick_result["processed_to"]
    == expected_tick_end
)
assert (
    first_tick_result["current_datetime"]
    == expected_tick_end
)
assert first_tick_result["transactions_inserted"] >= 0
assert first_tick_result["day_closed"] is False 
assert first_tick_result["close_result"] is None 

# ------------------------------------------------------------------
# 14. Read the generated transactions from the database
# ------------------------------------------------------------------
# Read every transaction currently stored for the first simulated date.
first_tick_transactions = (
    repository.get_transactions_for_date(
        expected_first_date
    )
)
# The number stored in the database must match the number reported by
# the worker.
assert len(first_tick_transactions) == (
    first_tick_result["transactions_inserted"]
)

# ------------------------------------------------------------------
# 15. Validate the transaction data
# ------------------------------------------------------------------
# Convert the database date column to standard Python date values.
stored_dates = (
    pd.to_datetime(first_tick_transactions["date"])
    .dt.date
)

# Every transaction generated during this tick must belong to the
# expected simulated day.
assert (
    stored_dates
    == expected_first_date
).all()

# Each transaction must have a unique transaction ID.
#
# is_unique is a property, so it does not use parentheses.
assert first_tick_transactions["transaction_id"].is_unique

# Expected revenue:
# quantity purchased × final price of one item
expected_revenue = (
    first_tick_transactions["quantity"]
    * first_tick_transactions["final_unit_price"]
)
assert np.allclose(
    first_tick_transactions["order_revenue"],
    expected_revenue,
)

# Expected ingredient cost:
# quantity purchased × ingredient cost of one item
expected_cost = (
    first_tick_transactions["quantity"]
    * first_tick_transactions["ingredient_cost"]
)
assert np.allclose(
    first_tick_transactions["order_cost"],
    expected_cost,
)

# Expected profit:
# order revenue − total ingredient cost
expected_profit = (
    first_tick_transactions["order_revenue"]
    - first_tick_transactions["order_cost"]
)
assert np.allclose(
    first_tick_transactions["profit"],
    expected_profit,
)

# ------------------------------------------------------------------
# 17. Confirm that the simulated day is still open
# ------------------------------------------------------------------

# The database began with 40 completed historical days.
#
# The current simulated day is not finished, so the history should
# still contain exactly 40 rows.
assert len(repository.get_daily_history()) == 40

# Predictions are created only after a complete day closes.
assert repository.get_latest_prediction() is None 

# ------------------------------------------------------------------
# 18. Confirm that the virtual clock was persisted
# ------------------------------------------------------------------

# Read the simulation state back from the database instead of trusting
# only the value returned by run_tick().
state_after_first_tick = repository.get_simulation_state()

# The state must exist because the worker was initialized earlier.
assert state_after_first_tick is not None 

# The time saved in the database should now be 07:15.
assert state_after_first_tick["current_datetime"] == expected_tick_end

# The state should remain running.
assert state_after_first_tick["status"] == "running"

print("first 15min simulation tick passed...")


