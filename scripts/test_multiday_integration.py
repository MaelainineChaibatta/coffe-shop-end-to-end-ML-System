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

# ------------------------------------------------------------------
# 19. Continue running ticks until the first day closes
# ------------------------------------------------------------------

# The first 15-minute tick was already processed earlier.
# Start the daily transaction counter with the number of transactions
# inserted during that first tick.

total_inserted_transactions = first_tick_result["transactions_inserted"]
# This variable will hold the result of the tick that closes the day.
# It starts as None because the day has not closed yet.
closing_tick_result = None 

# Run at most 60 additional ticks.
# The simulation advances by 15 virtual minutes per tick.
# The current time is 07:15 and the day closes at 20:00, so 60 ticks
# are more than enough.
#
for tick_number in range(60):
    tick_result = worker.run_tick()
    # Add the number of transactions generated during this tick to
    # the complete-day transaction counter.
    total_inserted_transactions += tick_result["transactions_inserted"]
    # The final tick of the day returns day_closed=True.
    if tick_result["day_closed"] is True:
        closing_tick_result = tick_result
        break

# ------------------------------------------------------------------
# 20. Confirm that the day successfully closed
# ------------------------------------------------------------------
assert closing_tick_result is not None
assert closing_tick_result["day_closed"] is True 
# close_result contains the output from DatabaseDayOrchestrator:
# - closed_date
# - daily_summary
# - predictions
close_result = closing_tick_result["close_result"]
assert close_result is not None
# The closed date is returned as an ISO string, for example:
# "2026-08-19".
assert close_result["closed_date"] == expected_first_date.isoformat()
# ------------------------------------------------------------------
# 21. Validate the final simulated interval
# ------------------------------------------------------------------
# The configured closing_hour is 19.
# This means the coffee shop accepts transactions during hour 19 and
# reaches its closing boundary at 20:00.
expected_closing_time = datetime.combine(
    expected_first_date,
    time(hour=20)
)
# The final tick should finish exactly at the closing boundary.
assert (
    closing_tick_result["processed_to"]
    == expected_closing_time
)
# ------------------------------------------------------------------
# 22. Validate all transactions from the completed day
# ------------------------------------------------------------------
# Read all transactions stored for the simulated date.
complete_day_transactions = (
    repository.get_transactions_for_date(
        expected_first_date
    )
)
# A completed coffee-shop day must contain transactions.
assert total_inserted_transactions > 0
# The number of database rows must equal the total number reported by
# every worker tick, including the first 07:00–07:15 tick.
assert len(complete_day_transactions) == total_inserted_transactions
# Every transaction ID for the completed day should remain unique.
assert complete_day_transactions["transaction_id"].is_unique
# ------------------------------------------------------------------
# 23. Validate the new daily summary
# ------------------------------------------------------------------
# Before generating this day, the database contained 40 historical
# summaries.
# Closing the generated day should add exactly one new summary.
history_after_close = repository.get_daily_history()
assert len(history_after_close) == 41
# The newly inserted summary should be the final chronological row.
latest_summary = history_after_close.iloc[-1]
assert(
    pd.to_datetime(latest_summary["date"]).date()
    == expected_first_date
)
# Confirm that this date exists exactly once in the daily history.
#
# This protects the system from accidentally inserting the same
# completed day more than once.
history_dates=(
    pd.to_datetime(history_after_close["date"])
    .dt.date
)
assert(
    history_dates
    == expected_first_date
).sum() == 1
# A completed business day should contain positive business totals.
assert latest_summary["total_transactions"] > 0
assert latest_summary["total_customers"] > 0
assert latest_summary["total_items_sold"] > 0
assert latest_summary["total_revenue"] > 0
assert latest_summary["total_profit"] > 0
# The summary returned directly by the orchestrator should also belong
# to the expected completed date.
assert close_result["daily_summary"]["date"] == expected_first_date.isoformat()
# ------------------------------------------------------------------
# 24. Validate the saved ML prediction
# ------------------------------------------------------------------
# The end-of-day orchestrator should have:
#
# 1. Built the daily summary.
# 2. Generated model features.
# 3. Loaded the three production models.
# 4. Generated predictions.
# 5. Stored the predictions in the database.
latest_prediction = repository.get_latest_prediction()
assert latest_prediction is not None
# The prediction must belong to the day that just closed.
assert latest_prediction["as_of_date"] == expected_first_date
# These are the three prediction outputs required by the project.
prediction_columns = [
    "customers_next_day",
    "profit_next_7_days",
    "most_popular_coffee_next_7_days",
]
# Confirm that every prediction exists and is not missing.
for prediction_column in prediction_columns:
    assert prediction_column in latest_prediction
    assert latest_prediction[prediction_column] is not None

# The predictions returned by close_day() should match the predictions
# persisted in the database.
for prediction_column in prediction_columns:
    assert (
        close_result["predictions"][prediction_column]
        == latest_prediction[prediction_column]
    )
# ------------------------------------------------------------------
# 25. Validate the transition to the next virtual day
# ------------------------------------------------------------------

# After closing the first generated day, the worker should automatically
# move to the following calendar day.
expected_next_date = (
    expected_first_date
    + timedelta(days=1)
)
# Every new simulated business day begins at the configured opening
# hour, which is 07:00.
expected_next_start = datetime.combine(
    expected_next_date,
    time(hour=7)
)
# Read the new state from the database.
state_after_close = repository.get_simulation_state()
assert state_after_close is not None
# The virtual clock should now point to the next day at 07:00.
assert(
    state_after_close["current_datetime"]
    == expected_next_start
)
# The worker remains running so it can immediately process the next
# simulated day.
assert state_after_close["status"] == "running"
# Turbo configuration should remain unchanged.
assert state_after_close["tick_seconds"] == 0.5
assert state_after_close["virtual_minutes_per_tick"] == 15

# ------------------------------------------------------------------
# 26. Confirm that the next day has not generated data yet
# ------------------------------------------------------------------
# The virtual clock has moved to the next date, but no tick has been
# processed for that day yet.
next_day_transactions = (
    repository.get_transactions_for_date(
        expected_next_date
    )
)
assert next_day_transactions.empty
print("first complete simulated day passed...")





